"""Offline diagnostic only. Never imported by the control client."""

import ast
import json
import sys
from pathlib import Path

import numpy as np
from vision import Camera, Track

root = Path(sys.argv[1])
meta = ast.literal_eval(
    next(line for line in open(sys.argv[2]) if "intrinsic_matrix" in line)
)
frames = np.load(root / "depth.npz")
cam = Camera(meta, frames["depth"].shape[1:])
track = Track()
rows = list(map(json.loads, open(root / "env_0/events.jsonl")))
clock = {round(r["sim_time_s"] * 20): r for r in rows if r["type"] == "state"}
out = {}
for n in (1, 2, 4):
    stamps = [
        r["sim_time_s"]
        for r in rows
        if r["type"] == "action_chunk_accepted" and r["count"] == n
    ]
    times = np.diff(stamps) * 1000
    out[str(n)] = dict(
        count=len(stamps),
        median_ms=round(np.median(times)),
        p95_ms=round(np.percentile(times, 95)),
    )
    assert len(stamps) >= 30
samples = []
for t, d in zip(frames["t"], frames["depth"]):
    item = track.feed(t, cam.find(d))
    if item:
        samples.append(item)
        assert not track.feed(t, []) and not track.feed(t - 0.05, [])
assert not cam.find(np.zeros_like(d))
errors = {}
for dt in (0.1, 0.3, 0.5):
    pairs = []
    for _, t, p, v in samples:
        k = round(t * 20)
        positions = clock[k]["entity_positions"]
        ball = min(
            ("ball" + str(i) for i in range(5)),
            key=lambda b: np.linalg.norm(positions[b][:2] - p),
        )
        assert np.linalg.norm(positions[ball][:2] - p) < 0.025
        if k + round(dt * 20) not in clock:
            continue
        target = clock[k + round(dt * 20)]["entity_positions"][ball]
        if abs(target[2] - 0.818) > 0.005:
            continue
        pred = p + v * dt * (1 - 0.013 * dt)
        pairs.append(
            [np.linalg.norm(target[:2] - p), np.linalg.norm(target[:2] - pred)]
        )
    a = np.array(pairs) * 1000
    errors[str(dt)] = dict(
        n=len(a),
        hold_mm=np.percentile(a[:, 0], [50, 95]).tolist(),
        forecast_mm=np.percentile(a[:, 1], [50, 95]).tolist(),
        inside_8mm=int((a[:, 1] < 8).sum()),
    )
assert errors["0.3"]["forecast_mm"][0] < errors["0.3"]["hold_mm"][0]
print(
    json.dumps(
        dict(
            intervals=out,
            estimates=errors,
            tracks=track.serial,
            observations=len(samples),
        ),
        indent=2,
    )
)
