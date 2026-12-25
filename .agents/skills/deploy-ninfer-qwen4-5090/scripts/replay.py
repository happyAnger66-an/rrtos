#!/usr/bin/env python3
"""Replay the prior agent's parcel crops over SSE. Record time to first content and complete response."""
import json,base64,urllib.request,time,statistics,sys
from pathlib import Path
d=Path(sys.argv[1] if len(sys.argv)>1 else '../ruabench/runs/qwen-20261225-111423')
records=[]
for row in map(json.loads,(d/'decisions.jsonl').read_text().splitlines()):
 if 'image' not in row: continue
 name=row['image']
 url='data:image/png;base64,'+base64.b64encode((d/(name+'.png')).read_bytes()).decode()
 prompt=('Read the black digit printed on the white label of the central parcel. '
         +row['instruction']+' Decide whether to pick this parcel. '
         'If the digit is hidden, unreadable or absent return 0 and WAIT. '
         'Return only JSON {"digit":0,"skill":"WAIT"} or {"digit":N,"skill":"PICK"}. '
         'Report the actual digit 1 to 6 even when it does not match; use WAIT on mismatch.')
 content=[dict(type='image_url',image_url=dict(url=url)),dict(type='text',text=prompt)]
 payload=dict(model='qwen4-35b-a3b',temperature=0,max_tokens=64,stream=True,reasoning_effort='none',messages=[dict(role='user',content=content)])
 req=urllib.request.Request('http://127.0.0.1:18784/v1/chat/completions',json.dumps(payload).encode(),{'Content-Type':'application/json'})
 answer=''
 t=time.perf_counter()
 with urllib.request.urlopen(req,timeout=60) as f:
  for line in f:
   if not line.startswith(b'data:'): continue
   if line[5:].strip()==b'[DONE]':break
   choices=json.loads(line[5:]).get('choices',[])
   if not choices:continue
   part=choices[0]['delta'].get('content')
   if part:
    if not answer:first=time.perf_counter()
    answer+=part
 elapsed=time.perf_counter()-t
 if not answer:raise RuntimeError(name)
 record=dict(image=name,ttft_ms=round(1000*(first-t),2),http_ms=round(elapsed*1000,2),answer=answer)
 records.append(record)
 print(json.dumps(record,ensure_ascii=False),flush=True)
print('Median ms', {k:statistics.median(r[k] for r in records) for k in ['ttft_ms','http_ms']},file=sys.stderr)
