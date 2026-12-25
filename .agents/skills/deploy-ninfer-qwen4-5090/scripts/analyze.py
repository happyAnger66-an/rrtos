#!/usr/bin/env python3
"""Post-run only. Recover the official scene layout and compare it to the actual decisions."""
import sys,json,re
from pathlib import Path
import numpy as np
from ruabench.runner.config import resolve_episode,create_task
def rows(p):
 with p.open() as f:
  for line in f:yield json.loads(line)
def stats(a):
 if not a:return {'n':0,'p50':None,'p95':None}
 return dict(n=len(a),p50=round(float(np.percentile(a,50)),3),p95=round(float(np.percentile(a,95)),3))
def analyze(p):
 e=p/'env_0'
 r=json.loads((e/'result.json').read_text())
 seed=r['seed']
 c=resolve_episode("C-TR-01",scene="warehouse",seed=seed,difficulty="realtime",camera=True,depth=True)
 t=create_task(c.task_id,c.task)
 t.sample_episode(seed)
 assert str(t.target_number) in r['instruction']
 layout=[x.parameters['usd_path'].split('/')[-2] for x in t.parcels]
 target=int(t.target_parcel.split('_')[1])
 states=[(j['sim_time_s'],j['entity_positions']) for j in rows(e/'events.jsonl') if j['type']=='state']
 assert np.allclose(states[0][1]['receiver'][:2],t.receiver_center,atol=.001)
 assert len(layout)==len([x for x in states[0][1] if x.startswith('parcel_')])
 tr=[(s,pos[t.target_parcel]) for s,pos in states]
 near=[s for s,(x,y,z) in tr if -.265<y<.125 and .005<x<.195 and .83<z<.93]
 def at(s):
  return min(states,key=lambda pair:abs(pair[0]-s))[1]
 llm=[];calls=[];checks=[];pick=None
 for j in rows(p/'decisions.jsonl'):
  if 'time' in j:checks.append(j['time'])
  if 'response' in j:
   llm.append(j['elapsed']*1000)
   image=j['image']
  if 'decision' in j:
   pos=at(j['t'])
   err,idx=min((abs(pos['parcel_'+str(i)][1]-j['y']),i) for i in range(len(layout)))
   calls.append(dict(t=j['t'],image=image,ms=round(llm[-1],2),y=round(j['y'],4),match=layout[idx] if err<.06 else None,dy=round(err,4),answer=j['decision']))
  if 'pick' in j:pick=j['pick']
 policy=[j['inference_s']*1000 for j in rows(e/'policy-events.jsonl') if j['type']=='inference_returned']
 info=dict(seed=seed,run=p.name,target=layout[target],index=target,layout=layout,valid=r['valid'],outcome=r['outcome'],score=r['task_result']['score'],reason=r['task_result']['reason'],seconds=r['sim_time_s'],http=stats(llm),policy=stats(policy),window=[min(near),max(near)] if near else [],checks=[(s,round(at(s)[t.target_parcel][1],3)) for s in checks if s in near or (near and near[0]-.1<=s<=near[-1]+.1)],pick=pick,peak_z=round(max(x[2] for _,x in tr),4),calls=calls)
 print(seed,info['target'],info['outcome'],info['score'],info['http'],info['window'],info['checks'],pick,info['peak_z'],[(x['t'],x['match'],x['answer'].get('digit')) for x in calls])
 (p/'analysis.json').write_text(json.dumps(info,indent=2,ensure_ascii=False))
 return info,llm
a=[analyze(Path(p)) for p in sys.argv[1:]]
valid=[x for x in a if x[0]['valid']]
print('valid',len(valid),'successes',sum(x[0]['outcome']=='success' for x in valid),'HTTP ms',stats([v for _,l in valid for v in l]))
