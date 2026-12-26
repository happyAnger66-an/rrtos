"""Offline paired replay of the same PNG with/without the measurement."""
from pathlib import Path
import json
import os
import sys
from PIL import Image
from sort_parcels import query, inspection_prompt

root = Path(sys.argv[1])
dest = Path(os.environ['OUT'])
dest.mkdir(parents=True, exist_ok=False)
for i in range(1, 6):
    run = root/f'sort-fusion-realtime-s{i}'
    for e in map(json.loads, (run/'decisions.jsonl').read_text().splitlines()):
        if not e.get('image','').startswith('check'):
            continue
        pic = Image.open(run/(e['image']+'.png'))
        prompt = inspection_prompt(e['gap'])
        hidden = prompt.replace(f"{e['gap']*1000:.2f} mm", "unavailable")
        assert hidden != prompt
        record = dict(seed=i, t=e['t'], gap=e['gap'], online=e['response'])
        for mode, text in [('hidden',hidden),('shown',prompt)]:
            record[mode] = query(pic, text, f"s{i}_{e['image']}_{mode}", dict(sim_time_s=e['t']))
        print(json.dumps(record), flush=True)
