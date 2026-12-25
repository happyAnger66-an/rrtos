"""Score saved crops by object ID. Simulator labels are used only after inference."""
import json
from collections import Counter
from pathlib import Path
from statistics import median

root = Path(__file__).resolve().parent
pairs = [json.loads(s) for s in (root/'pairs.jsonl').read_text().splitlines()]
by_id = {(r['seed'],r['image']):r for r in pairs}
assert len(by_id) == len(pairs) == 524
rows = []
for seed in range(1,6):
    a = json.loads((root.parent/'p0-1-wait5'/f'seed{seed}'/'analysis.json').read_text())
    target = a['target'].split('_')[1]
    for c in a['calls']:
        r = by_id.pop((seed,c['image']))
        text = r['joint']['text']
        try:
            joint = json.loads(text[text.index('{'):text.rindex('}')+1])
        except ValueError:
            joint = {}
        digit = r['ocr']['text'].strip()
        if digit not in list('0123456'):
            digit = '?'
        shape, truth, side = c['match'].split('_')
        row = dict(seed=seed,image=c['image'],shape=shape,side=side,truth=truth,target=target)
        for mode, answer in [('old',c['answer']),('joint',joint),('ocr',dict(digit=digit,skill='PICK'))]:
            value = str(answer.get('digit','?'))
            pick = value == target and answer.get('skill') == 'PICK'
            row[mode] = value
            row[mode+'_pick'] = pick
        rows.append(row)
assert not by_id

def stats(batch):
    out = dict(n=len(batch))
    for mode in ['old','joint','ocr']:
        out[mode] = dict(correct=sum(r[mode]==r['truth'] for r in batch),
                         zero=sum(r[mode]=='0' for r in batch),
                         invalid=sum(r[mode] not in list('0123456') for r in batch),
                         tp=sum(r[mode+'_pick'] and r['truth']==r['target'] for r in batch),
                         fp=sum(r[mode+'_pick'] and r['truth']!=r['target'] for r in batch))
    return out

summary = dict(all=stats(rows),target=stats([r for r in rows if r['truth']==r['target']]))
for field in ['shape','side','seed']:
    for value in sorted({r[field] for r in rows}):
        summary[str(value)] = stats([r for r in rows if r[field]==value])
summary['paired'] = dict(Counter(('hit' if r['joint']==r['truth'] else 'miss')+'_'+('hit' if r['ocr']==r['truth'] else 'miss') for r in rows))
summary['unique_png'] = len({r['sha256'] for r in pairs})
for mode in ('joint','ocr'):
    times = sorted(r[mode]['ms'] for r in pairs)
    x = .95*(len(times)-1)
    i = int(x)
    summary[mode+'_ms'] = [round(median(times),2),round(times[i]+(x-i)*(times[i+1]-times[i]),2)]
print(json.dumps(summary,indent=2))
