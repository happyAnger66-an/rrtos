#!/usr/bin/env python3
"""Replay saved candidate crops only after scoring. Never send answers or scene metadata."""
import sys,urllib.request,json,base64
from pathlib import Path
def ask(pic,text):
 url='data:image/png;base64,'+base64.b64encode(pic.read_bytes()).decode()
 content=[dict(type='image_url',image_url=dict(url=url)),dict(type='text',text=text)]
 payload=dict(model='qwen4-35b-a3b',temperature=0,max_tokens=64,reasoning_effort='none',messages=[dict(role='user',content=content)])
 req=urllib.request.Request('http://127.0.0.1:18784/v1/chat/completions',json.dumps(payload).encode(),{'Content-Type':'application/json'})
 with urllib.request.urlopen(req,timeout=60) as f:return json.load(f)['choices'][0]['message']['content']
for s in sys.argv[1:]:
 d=Path(s)
 rec=[]
 for row in map(json.loads,(d/'decisions.jsonl').read_text().splitlines()):
  if 'image' not in row:continue
  pic=d/(row['image']+'.png')
  prompt=('Read the black digit printed on the white label of the central parcel. '
           'Task: '+row['instruction']+' Decide whether to pick this parcel. '
           'If the digit is hidden, unreadable or absent return 0 and WAIT. '
           'Return only JSON {"digit":0,"skill":"WAIT"} or {"digit":N,"skill":"PICK"}. '
           'Report the actual digit 1 to 6 even when it does not match; use WAIT on mismatch.')
  ocr='Read the black digit printed on the white label of the central parcel. Reply with just one digit. If the digit is hidden, unreadable or absent return 0.'
  r=dict(image=row['image'],original=row['response'],replay=ask(pic,prompt),no_task_prefix=ask(pic,prompt.replace('Task: ','',1)),ocr=ask(pic,ocr))
  rec.append(r)
  print(d.name,row['image'],r['replay'].strip(),r['ocr'].strip())
 (d/'probe.json').write_text(json.dumps(rec,indent=2))
