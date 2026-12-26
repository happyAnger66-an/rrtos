"""Replay client receipts in simulator time. All times in seconds."""
import gzip
import json
import sys
from bisect import bisect_right
from pathlib import Path

CLEAR = {1: [3.50, 13.75, 23.50], 2: [3.50, 13.60, 23.65], 3: [3.75, 13.55, 23.55]}


def analyze(root, seed, group):
    base = root / f'seed{seed}' / group
    result = json.loads((base / 'result.json').read_text())
    with gzip.open(base / 'evidence.json.gz') as f:
        data = json.load(f)
    task = result['task_result']
    assert result['valid'] and result['seed'] == seed
    assert task['metrics']['released_count'] == len(CLEAR[seed])
    clock = data['clock']
    ticks = [r[0] for r in clock]
    assert ticks == sorted(ticks)

    def arrival(img):
        now = img['received']
        i = bisect_right(ticks, now)
        t = img['sim']
        if 0 < i < len(clock):
            a, b = clock[i-1:i+1]
            t = max(t, a[1] + (b[1]-a[1]) * (now-a[0]) / (b[0]-a[0]))
        elif i == len(clock):
            t = data['end'][1]
        return max(t, img['capture'])

    images = sorted(data['images'], key=lambda v: v['received'])
    for img in images:
        img['at'] = arrival(img)
    balls = []
    for j, start in enumerate(CLEAR[seed]):
        end = data['end'][1]
        for k, (_, t, pos) in enumerate(clock):
            if t < start:
                continue
            x, y, z = pos[j]
            if not (-.28 <= x <= .23 and -.75 <= y <= .55 and z >= .60):
                end = min(end, clock[k-1][1])
                break
        assert end > start
        ids, checks, times = set(), set(), []
        for img in images:
            if start <= img['capture'] <= img['at'] < end:
                if img['frame'] not in ids and img['crc'] not in checks:
                    ids.add(img['frame'])
                    checks.add(img['crc'])
                    times.append(img['at'])
        balls.append(dict(start=start, end=end, frames=len(times),
                          first_ms=round(1000*(times[0]-start)) if times else None,
                          left_ms=round(1000*(end-times[1])) if len(times)>1 else None))
    incidents = sum(len(data['timing'][key]['incidents']) for key in ('clock', 'image'))
    return dict(balls=balls, alerts=incidents, score=task['score'], receipts=len(images),
                duration=data['end'][1]), images, data['actions']


def main(root):
    results = {}
    for seed in CLEAR:
        b, _, actions = analyze(root, seed, 'B')
        c, _, other = analyze(root, seed, 'C')
        assert {tuple(a[1]) for a in actions + other} == {tuple(actions[0][1])}
        results[str(seed)] = dict(B=b, C=c)
    print(json.dumps(results, indent=2))
    for pair in results.values():
        def covered(g):
            return sum(v['frames'] >= 2 for v in pair[g]['balls'])
        assert covered('C') - covered('B') >= .30 * len(pair['B']['balls'])
        assert pair['C']['alerts'] == 0


if __name__ == '__main__':
    main(Path(sys.argv[1]))
