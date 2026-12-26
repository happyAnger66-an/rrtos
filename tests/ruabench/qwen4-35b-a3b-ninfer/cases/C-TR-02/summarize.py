"""Recompute the official component breakdown from preserved RUABench logs."""
from pathlib import Path
from statistics import mean, median
import json

root = Path(__file__).resolve().parent
components = ['grasp_parcel_first','grasp_parcel_second','grasp_tube_first','grasp_tube_second',
              'place_red','place_red2','place_blue','place_blue2','native','completion_adjustment']


def summarize(mode):
    runs, requests = [], []
    for d in sorted(root.glob('seed*/'+mode)):
        a = json.loads((d/'result.json').read_text())
        assert a['valid'] and a['task_id']=='C-TR-02' and d.parent.name == 'seed'+str(a['seed'])
        assert (a['mode']=='offline') == (mode=='offline')
        task = a['task_result']
        m = task['metrics']
        pts = {k:m['score_'+k] for k in components}
        assert sum(pts.values()) == task['score']
        calls = list(map(json.loads,(d/'decisions.jsonl').read_text().splitlines()))
        latencies = [v['elapsed']*1000 for v in calls if 'response' in v]
        requests.extend(latencies)
        runs.append(dict(seed=a['seed'],mode=mode,outcome=a['outcome'],reason=task['reason'],
                         seconds=a['sim_time_s'],score=task['score'],parts=pts,
                         extracted=m['extracted_count'],sorted=m['sorted_count'],
                         commands=sum('pick' in v for v in calls),queries=len(latencies),
                         out_of_limit=a['out_of_limit_count']))
    successes = [v for v in runs if v['outcome']=='success']
    requests.sort()
    i = (len(requests)-1)*.95
    q = int(i)
    return dict(success=len(successes),episodes=len(runs),mean_score=mean(v['score'] for v in runs),
                mean_success_s=mean(v['seconds'] for v in successes) if successes else None,
                mean_parts={k:mean(v['parts'][k] for v in runs) for k in components},
                extracted=sum(v['extracted'] for v in runs), sorted=sum(v['sorted'] for v in runs),
                requests=len(requests),http_p50_ms=round(median(requests),2),
                http_p95_ms=round(requests[q]+(i-q)*(requests[q+1]-requests[q]),2),runs=runs)


if __name__=='__main__':
    data = {mode:summarize(mode) for mode in ('offline','realtime')}
    assert [v['seed'] for v in data['offline']['runs']] == [v['seed'] for v in data['realtime']['runs']]
    print(json.dumps(data,indent=2))
