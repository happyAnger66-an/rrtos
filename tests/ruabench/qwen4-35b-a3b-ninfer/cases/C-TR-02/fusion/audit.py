"""Post-run audit only. Never import this from the agent."""
from pathlib import Path
import json
import sys


def audit(folder):
    env = folder/'env_0'
    checks = {round(e['t'],3):e for e in map(json.loads,(folder/'decisions.jsonl').read_text().splitlines()) if 'held' in e}
    output = []
    with (env/'events.jsonl').open() as f:
        for frame in map(json.loads, f):
            if frame['type'] != 'state':
                continue
            t = round(frame['sim_time_s'],3)
            if t in checks:
                pos = frame['entity_positions']
                output.append(dict(t=t, xyz_m={k:[round(v,4) for v in pos[k]] for k in ('red','red2','blue','blue2')}))
    assert len(output)==len(checks)
    return output


if __name__ == '__main__':
    root = Path(sys.argv[1])
    print(json.dumps({f'{prefix}-{i}':audit(root/f'{prefix}-realtime-s{i}')
                      for i in range(1,int(sys.argv[2])+1) for prefix in ('sort-c','sort-fusion')},indent=2))
