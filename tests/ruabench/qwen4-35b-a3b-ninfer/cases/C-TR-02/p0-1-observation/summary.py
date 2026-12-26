"""Verify timing gates and build the five paired comparisons from collected stats."""
import json
import statistics as st
from pathlib import Path


def read(root):
    records = {}
    for group in 'ABC':
        records[group]=[json.loads((root/f'seed{s}'/group/'stats.json').read_text()) for s in range(1,6)]
        for i,r in enumerate(records[group],1):
            assert r['seed']==i and r['grabs'] and not r['partial']
            assert all(g['ticks']==115 for g in r['grabs'])
    return records


def summarize(data):
    grabs=[g for r in data['C'] for g in r['grabs']]
    def median_rate(key):
        return st.median([g[key]['hz'] for g in grabs])
    increases=[round(100*(c['grabs'][0]['wall_s']/b['grabs'][0]['wall_s']-1),3)
               for b,c in zip(data['B'],data['C'])]
    checks = dict(
        TC02=all(min(g['vision']['n'],g['state']['n'],g['different_rgb'],g['different_depth'])>=2 for g in grabs),
        TC03=median_rate('vision')>=10 and median_rate('state')>=15 and
             all(g['age_ms']['p95']<=150 for g in grabs),
        TC04=st.median(increases)<=5 and not any(r['limit'] or any(r['alarms'].values())
                for rows in data.values() for r in rows))
    groups={}
    for key,rows in data.items():
        groups[key]=dict(scores=[r['score'] for r in rows],
                         successes=sum(r['outcome']=='success' for r in rows),
                         mean_score=st.mean(r['score'] for r in rows),
                         extracted=sum(r['extracted'] for r in rows),
                         sorted=sum(r['sorted'] for r in rows),
                         model_calls=sum(r['model_ms']['n'] for r in rows),
                         median_run_p50_ms=st.median(r['model_ms']['p50'] for r in rows),
                         median_run_p95_ms=st.median(r['model_ms']['p95'] for r in rows))
    return dict(checks=checks,groups=groups,grabs=len(grabs),vision_hz=median_rate('vision'),
                state_hz=median_rate('state'),worst_grab_p95_ms=max(g['age_ms']['p95'] for g in grabs),
                worst_upper_p95_ms=max(g['age_upper_ms']['p95'] for g in grabs),
                longest_vision_gap_ms=max(g['vision']['gap_max_ms'] for g in grabs),
                longest_state_gap_ms=max(g['state']['gap_max_ms'] for g in grabs),
                vision_count=sum(g['vision']['n'] for g in grabs),state_count=sum(g['state']['n'] for g in grabs),
                paired_pct=increases,median_pct=st.median(increases))


if __name__=='__main__':
    import sys
    result=summarize(read(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent))
    print(json.dumps(result,indent=2))
    assert all(result['checks'].values())
