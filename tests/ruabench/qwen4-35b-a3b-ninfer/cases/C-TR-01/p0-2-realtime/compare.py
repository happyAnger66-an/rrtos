"""Paired official task metrics first, then policy diagnostics."""
import json
from pathlib import Path
from statistics import mean, median

BASE = Path(__file__).resolve().parent
STAGES = ('target_intercepted','inside_supported','released_stable','other_parcels_retained','finish')

def aggregate(root):
    runs, latencies = [], []
    for seed in range(1,6):
        folder = root / f'seed{seed}'
        result = json.loads((folder/'result.json').read_text())
        details = json.loads((folder/'analysis.json').read_text())
        assert result['seed'] == seed and result['valid'] and details['valid']
        labels = result['task_result']
        metrics = labels['metrics']
        req = [json.loads(x) for x in (folder/'decisions.jsonl').read_text().splitlines()]
        requests = [x for x in req if 'response' in x]
        assert len(requests) == len(details['calls'])
        latencies.extend(x['elapsed']*1000 for x in requests)
        target = details['target']
        target_calls = [x for x in details['calls'] if x['match']==target]
        def correct(x):
            return x['match'] is not None and str(x['answer'].get('digit')) == x['match'].split('_')[1]
        runs.append(dict(seed=seed, instruction=result['instruction'],target=target,success=result['outcome']=='success',
                         score=labels['score'],reason=labels['reason'],seconds=result['sim_time_s'],
                         stages={s:metrics['subtask_'+s] for s in STAGES},pick_s=details['pick'],
                         requests=len(requests),correct=sum(map(correct,details['calls'])),
                         target_calls=len(target_calls),target_correct=sum(map(correct,target_calls))))
    latencies.sort()
    k=.95*(len(latencies)-1)
    i=int(k)
    return dict(success=sum(r['success'] for r in runs),valid=len(runs),mean_score=mean(r['score'] for r in runs),
                stages={s:sum(r['stages'][s] for r in runs) for s in STAGES},
                submissions=sum(r['pick_s'] is not None for r in runs),
                requests=len(latencies),p50_ms=round(median(latencies),2),
                p95_ms=round(latencies[i]+(latencies[i+1]-latencies[i])*(k-i),2),runs=runs)

if __name__=='__main__':
    a=aggregate(BASE.parent/'p0-1-wait5')
    b=aggregate(BASE)
    for x,y in zip(a['runs'],b['runs']):
        assert x['instruction']==y['instruction'] and x['target']==y['target']
    print(json.dumps(dict(joint=a,ocr=b),indent=2,ensure_ascii=False))
