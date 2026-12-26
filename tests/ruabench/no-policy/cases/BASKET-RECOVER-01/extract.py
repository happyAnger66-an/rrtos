"""Postprocess only. Keep the clock, task evidence and public RGB receipt trace."""
import gzip
import json
import sys
from pathlib import Path


def rows(path):
    with path.open() as f:
        yield from map(json.loads,f)


def extract(item):
    src = Path('runs')/(sys.argv[1]+ '-'+item)
    env = src/'env_0'
    out = Path('ball01/results')/('seed'+item[1])/item[0]
    out.mkdir(parents=True,exist_ok=True)
    r=json.loads((env/'result.json').read_text())
    assert r['seed']==int(item[1]) and r['valid'] and r['task_id']=='BASKET-RECOVER-01' and r['mode']=='realtime'
    (out/'result.json').write_text(json.dumps(r,indent=2)+'\n')
    log=list(rows(src/'trace.jsonl'))
    assert log[-1]==dict(channel='closed',errors=[],drops=0)
    assert any(v['channel']=='observe' for v in log)==(item[0]=='C')
    frames={v['frame_id']:v['sim_time_s'] for v in rows(env/'video/frames.jsonl') if 'frame_id' in v}
    images=[v for v in log if v['channel']=='image']
    assert all(v['camera']=='external' and abs(frames[v['frame']]-v['capture'])<1e-5 for v in images)
    clock=[]
    actions=[]
    for v in rows(env/'events.jsonl'):
        if v['type']=='state':
            clock.append([v['monotonic_s'],v['sim_time_s'],[v['entity_positions']['ball'+str(i)] for i in range(5)]])
        if v['type']=='action_chunk_accepted':
            assert v['count']==115
            assert all(a['kind']=='joint_abs' and a['duration_s']==.05 and a['gripper_width_m']==.08
                       and a['values']==v['actions'][0]['values'] for a in v['actions'])
            actions.append([v['sim_time_s'],v['actions'][0]['values']])
        if v['type']=='environment_finished':
            end=[v['monotonic_s'],v['sim_time_s']]
    assert actions
    timing=json.loads((src/'result.json').read_text())['realtime_timing']
    with gzip.open(out/'evidence.json.gz','wt') as f:
        json.dump(dict(clock=clock,end=end,images=images,actions=actions,timing=timing),f)
    print(item,len(images),r['sim_time_s'])


if __name__=='__main__':
    for item in sys.argv[2:]:
        extract(item)
