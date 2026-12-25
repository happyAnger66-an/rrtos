#!/usr/bin/env python3
"""Exercise OpenAI-compatible text and image requests without exposing the server."""
import base64,json,time,urllib.request,sys,statistics
from pathlib import Path
def invoke(content):
 payload=dict(model='qwen4-35b-a3b',reasoning_effort='none',temperature=0,max_tokens=64,
              messages=[dict(role='user',content=content)])
 req=urllib.request.Request('http://127.0.0.1:18784/v1/chat/completions',json.dumps(payload).encode(),{'Content-Type':'application/json'})
 t=time.monotonic()
 try:
  with urllib.request.urlopen(req,timeout=90) as f:r=json.load(f)
 except urllib.error.HTTPError as e:
  print(e.read()[:600]);raise
 ms=1000*(time.monotonic()-t)
 ans=r['choices'][0]['message']['content']
 print(json.dumps(dict(ms=round(ms,2),answer=ans,usage=r.get('usage')),ensure_ascii=False),flush=True)
 return ans,ms
assert '42' in invoke('Reply with just the result of 6 times 7.')[0]
p=Path(sys.argv[1] if len(sys.argv)>1 else '../ruabench/runs/qwen-20261225-111423/t005675-0.png')
url='data:image/png;base64,'+base64.b64encode(p.read_bytes()).decode()
content=[dict(type='image_url',image_url=dict(url=url)),dict(type='text',text='Read the black digit printed on the white label of the central parcel. Reply with just one digit.')]
samples=[]
for i in range(6):
 ans,ms=invoke(content)
 if ans.strip()!='5':raise ValueError('wrong label: '+ans)
 if i:samples.append(ms)
print('Repeated image warm HTTP median ms',round(statistics.median(samples),2))
