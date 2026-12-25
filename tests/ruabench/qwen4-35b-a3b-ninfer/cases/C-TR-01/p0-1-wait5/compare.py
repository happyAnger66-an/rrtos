"""Compare C-TR-01 logs after the simulator has stopped. Python 3, no dependencies."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def percentile(xs, q):
    a = sorted(xs)
    if not a:
        return None
    x = (len(a) - 1) * q
    i = int(x)
    return round(a[i] + (x-i) * (a[min(i+1,len(a)-1)] - a[i]), 2)

def summarize(folder):
    result, http, gaps = [], [], []
    for seed in range(1,6):
        case = folder / f'seed{seed}'
        a = json.loads((case / 'analysis.json').read_text())
        assert a['valid'] and a['seed'] == seed
        events = [json.loads(line) for line in (case / 'decisions.jsonl').read_text().splitlines()]
        requests = [e['elapsed']*1000 for e in events if 'response' in e]
        assert len(requests) == a['http']['n']
        http.extend(requests)
        calls = [c for c in a['calls'] if c['match'] == a['target']]
        times = sorted(set(c['t'] for c in calls))
        gaps.extend(round((y-x)*1000) for x,y in zip(times,times[1:]))
        correct = [c['t'] for c in calls if str(c['answer'].get('digit')) == a['target'].split('_')[1]]
        result.append(dict(seed=seed, target=a['target'],frames=len(times),correct=len(correct),
                           first_correct=correct[0] if correct else None, pick_s=a['pick'],
                           requests=len(requests),score=a['score'],outcome=a['outcome']))
    return dict(seeds=result, requests=len(http), p50_ms=percentile(http,.5), p95_ms=percentile(http,.95),
                target_frames=sum(a['frames'] for a in result),target_gap_median_ms=percentile(gaps,.5),
                success=sum(a['outcome']=='success' for a in result))

if __name__ == '__main__':
    old = summarize(ROOT.parent / 'realtime-seeds-1-5')
    new = summarize(ROOT)
    assert [a['target'] for a in old['seeds']] == [a['target'] for a in new['seeds']]
    print(json.dumps(dict(wait120=old,wait5=new),indent=2))
