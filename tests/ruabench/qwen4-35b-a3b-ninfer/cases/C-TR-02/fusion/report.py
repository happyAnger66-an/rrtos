"""Paired real-time runs. Use HTTP wall time, excluding motion and image prep."""
import json
from pathlib import Path
from statistics import mean

here = Path(__file__).resolve().parent


def stats(samples):
    values = sorted(1000*x for x in samples)
    def percentile(p):
        i = (len(values)-1)*p
        k = int(i)
        return round(values[k]+(i-k)*(values[min(k+1,len(values)-1)]-values[k]), 2)
    return dict(n=len(values), p50_ms=percentile(.5), p95_ms=percentile(.95))


def group(fusion):
    rows, pre, post, pairs = [], [], [], []
    for seed in range(1, 6):
        d = here/f'seed{seed}' if fusion else here.parent/f'seed{seed}'/'realtime'
        a = json.loads((d/'result.json').read_text())
        assert a['valid'] and a['seed']==seed and a['task_id']=='C-TR-02' and a['mode']=='realtime'
        task = a['task_result']
        m = task['metrics']
        requests, decisions, pending = [], [], None
        for e in map(json.loads, (d/'decisions.jsonl').read_text().splitlines()):
            if 'response' in e:
                requests.append(e['elapsed'])
                if e['image'].startswith('check'):
                    assert fusion and pending is not None and (d/(e['image']+'.png')).is_file()
                    post.append(e['elapsed'])
                    pairs.append(pending+e['elapsed'])
                    pending = None
                else:
                    pre.append(e['elapsed'])
            if 'pick' in e and fusion:
                assert pending is None
                pending = requests[-1]
            if 'verified' in e:
                decisions.append([e['t'], round(e['gap']*1000,2), e['predicted'], e['verified']])
        assert pending is None
        assert len(requests)==(2 if fusion else 1)*sum('pick' in json.loads(line) for line in (d/'decisions.jsonl').read_text().splitlines())
        rows.append(dict(seed=seed, outcome=a['outcome'], score=task['score'],
                         extracted=m['extracted_count'], sorted=m['sorted_count'],
                         sim_s=a['sim_time_s'], http=stats(requests), checks=decisions,
                         subtasks={k:v for k,v in m.items() if k.startswith('score_')}))
    return dict(success=sum(r['outcome']=='success' for r in rows),
                mean_score=mean(r['score'] for r in rows),
                extracted=sum(r['extracted'] for r in rows), sorted=sum(r['sorted'] for r in rows),
                http=stats(pre+post), before=stats(pre), after=stats(post) if post else None,
                per_pick=stats(pairs if fusion else pre), runs=rows)


if __name__ == '__main__':
    baseline, fusion = group(False), group(True)
    # Manual review of item positions at each lift in audit.json, in check order.
    expected = ['TUBE BOX BOX TUBE', 'BOX TUBE EMPTY BOX', 'TUBE EMPTY TUBE',
                'EMPTY EMPTY EMPTY EMPTY', 'TUBE TUBE EMPTY']
    truth = {(r['seed'],c[0]):label for r,labels in zip(fusion['runs'],expected)
             for c,label in zip(r['checks'],labels.split())}
    replay = list(map(json.loads,(here/'replay.jsonl').read_text().splitlines()))
    assert len(replay)==len(truth)==18 and set(truth)=={(v['seed'],v['t']) for v in replay}
    correct = {key:sum(v[key]==truth[v['seed'],v['t']] for v in replay)
               for key in ('online','hidden','shown')}
    changed = sum(v['online']!=v['shown'] for v in replay)
    print(json.dumps(dict(baseline=baseline, fusion=fusion, correct=correct,
                          changed_on_repeat=changed), indent=2))
