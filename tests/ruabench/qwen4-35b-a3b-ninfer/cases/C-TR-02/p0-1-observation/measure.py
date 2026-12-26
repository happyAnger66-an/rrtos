"""Reduce RUABench logs to public timing evidence. No entity poses or simulator truth."""
import json
import statistics as st
import sys
from pathlib import Path

import numpy as np


def read(file):
    with file.open() as f:
        yield from map(json.loads, f)


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n')


def distribution(values):
    if not values:
        return {}
    return dict(n=len(values), p50=round(st.median(values), 3),
                p95=round(float(np.percentile(values,95)), 3), maximum=round(max(values), 3))


def extract(folder, out):
    env = folder/'env_0'
    result = json.loads((env/'result.json').read_text())
    deadline = json.loads((folder/'result.json').read_text())['realtime_timing']
    task = result['task_result']
    metrics = task['metrics']
    assert result['valid'] and result['mode']=='realtime' and result['task_id']=='C-TR-02'
    log = folder/'streams.jsonl'
    streams = list(read(log)) if log.exists() else []
    if streams:
        assert streams[-1]==dict(channel='closed', errors=[], log_drops=0)
        assert all(v.get('episode_id',result['episode_id'])==result['episode_id'] for v in streams)
    submit = {}
    counts = {}
    applied = {}
    done = {}
    timeline = []
    for v in read(env/'events.jsonl'):
        key = v.get('chunk_id',v.get('command_id'))
        kind = v['type']
        if kind=='state':
            timeline.append([v['monotonic_s'],v['sim_time_s']])
        elif kind=='interactive_action_submitted':
            assert key not in submit
            submit[key] = v
        elif kind=='action_chunk_accepted':
            assert key not in counts
            counts[key] = v['count']
        elif kind=='action_applied':
            applied.setdefault(key,[]).append(v['index'])
        elif kind=='action_chunk_completed':
            done[key] = v
    assert all(indices == list(range(len(indices))) for indices in applied.values())
    assert all(len(applied[k])==counts[k] for k in done)
    assert set(submit)==set(counts)
    for kind in ('submit','ack'):
        seq = [s['seq'] for s in streams if s['channel']==kind]
        if streams:
            assert seq==list(range(len(submit)))
    wall,sim = zip(*timeline)
    assert all(x<=y for x,y in zip(wall,wall[1:]))
    # No entity fields retained. Use adjacent simulation ticks to bound receipt age.
    frames = [v for v in streams if v['channel']=='observe']
    states = [v for v in streams if v['channel']=='motion_state']
    if frames:
        assert all(len(v['joints'])>=7 for v in states)
        assert all(len(v['pose'])==7 and v['shape']==[480,640] for v in frames)
    grabs = []
    for key in submit:
        if counts[key]!=115:
            continue
        start = submit[key]
        if key not in done:
            continue
        end = done[key]
        s0,s1 = start['sim_time_s'], end['sim_time_s']
        t0,t1 = start['monotonic_s'],end['monotonic_s']
        duration = s1-s0
        grab = dict(id=key,start=s0, end=s1, wall_s=round(t1-t0,6), ticks=len(applied[key]))
        for name,records in [('vision',frames),('state',states)]:
            rows = [r for r in records if r['fresh'] and s0<r['capture']<s1
                    and t0<r['received']<t1 and r['received']<end['monotonic_s']]
            ts = [r['capture'] for r in rows]
            assert ts==sorted(set(ts))
            grab[name] = dict(n=len(ts),hz=round(len(ts)/duration,3),
                              gap_max_ms=round(float(max(np.diff([s0]+ts+[s1])))*1000,2))
            if name=='vision' and rows:
                received = [v['received'] for v in rows]
                ages = (np.interp(received,wall,sim)-ts)*1000
                upper = (np.asarray(sim)[np.searchsorted(wall,received).clip(max=len(sim)-1)]-ts)*1000
                grab['age_ms'] = distribution(ages.tolist())
                grab['age_upper_ms'] = distribution(upper.tolist())
                grab['skew_ms'] = distribution([(v['sim']-v['capture'])*1000 for v in rows])
                grab['different_rgb'] = len(set(v['rgb_crc'] for v in rows))
                grab['different_depth'] = len(set(v['depth_crc'] for v in rows))
        grabs.append(grab)
    calls = [v['elapsed']*1000 for v in read(folder/'decisions.jsonl') if 'response' in v]
    report = dict(seed=result['seed'],episode=result['episode_id'],outcome=result['outcome'],
                  score=task['score'], extracted=metrics['extracted_count'], sorted=metrics['sorted_count'],
                  parts={k:v for k,v in metrics.items() if k.startswith('score_')},
                  sim_s=result['sim_time_s'], wall_s=result['wall_time_s'],
                  submissions=len(submit), completed=len(done), grabs=grabs,
                  partial=[k for k in submit if counts[k]==115 and k not in done],
                  alarms={k:deadline[k]['incidents'] for k in ('clock','image')},
                  limit=result['out_of_limit_count'], model_ms=distribution(calls))
    for label,records in [('vision',frames),('state',states)]:
        if records:
            report[label]=dict(rpc_ms=distribution([(v['received']-v['sent'])*1000 for v in records]),
                               duplicate=sum(not v['fresh'] for v in records))
    out.mkdir(parents=True,exist_ok=True)
    save(out/'stats.json',report)
    save(out/'result.json',result)
    with (out/'decisions.jsonl').open('w') as f:
        for event in read(folder/'decisions.jsonl'):
            if 'visible' not in event:
                print(json.dumps(event),file=f)
    # Keep only timestamps, sequence metadata, checksums and arm state.
    if frames:
        import gzip
        with gzip.open(out/'timing.jsonl.gz','wt') as f:
            for k in submit:
                if counts[k]==115 and k in done:
                    print(json.dumps(dict(chunk=k, begin=submit[k]['monotonic_s'],end=done[k]['monotonic_s'])),file=f)
            for v in streams:
                print(json.dumps(v), file=f)
            print(json.dumps(dict(clock=timeline)),file=f)
    return report


if __name__=='__main__':
    data=extract(Path(sys.argv[1]),Path(sys.argv[2]))
    print(data['score'],[(v['vision']['hz'],v['state']['hz'],v.get('age_ms',{}).get('p95')) for v in data['grabs']])
