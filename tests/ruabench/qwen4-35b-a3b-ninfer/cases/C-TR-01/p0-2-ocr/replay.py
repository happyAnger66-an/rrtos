"""Offline, single-request A/B with the historical Qwen4 server."""
import base64, hashlib, json, sys, time, urllib.request
from pathlib import Path

OCR = ('Read the black digit printed on the white label of the central parcel. '
       'Reply with just one digit. If the digit is hidden, unreadable or absent return 0.')

def original(instruction):
    return ('Read the black digit printed on the white label of the central parcel. '
            'Task: '+instruction+' Decide whether to pick this parcel. '
            'If the digit is hidden, unreadable or absent return 0 and WAIT. '
            'Return only JSON {"digit":0,"skill":"WAIT"} or {"digit":N,"skill":"PICK"}. '
            'Report the actual digit 1 to 6 even when it does not match; use WAIT on mismatch.')

def ask(data, prompt):
    url = 'data:image/png;base64,' + base64.b64encode(data).decode()
    content = [dict(type='image_url',image_url=dict(url=url)),dict(type='text',text=prompt)]
    payload = dict(model='qwen4-35b-a3b',temperature=0,max_tokens=64,reasoning_effort='none',
                   messages=[dict(role='user',content=content)])
    req = urllib.request.Request('http://127.0.0.1:18784/v1/chat/completions',
                                 json.dumps(payload).encode(),{'Content-Type':'application/json'})
    start = time.perf_counter()
    with urllib.request.urlopen(req, timeout=60) as f:
        result = json.load(f)
    return dict(text=result['choices'][0]['message']['content'],ms=round((time.perf_counter()-start)*1000,3))

if __name__ == '__main__':
    for seed, folder in enumerate(sys.argv[1:],1):
        d = Path(folder)
        for j in map(json.loads,(d/'decisions.jsonl').read_text().splitlines()):
            if 'image' not in j:
                continue
            data = (d/(j['image']+'.png')).read_bytes()
            row = dict(seed=seed,image=j['image'],sha256=hashlib.sha256(data).hexdigest())
            row['joint'] = ask(data,original(j['instruction']))
            row['ocr'] = ask(data,OCR)
            print(json.dumps(row),flush=True)
