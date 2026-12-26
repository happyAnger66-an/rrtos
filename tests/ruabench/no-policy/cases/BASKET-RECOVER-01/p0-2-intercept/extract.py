"""Offline evidence bundle. Requires no access to the live controller."""

import gzip
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np


def extract(name):
    root = Path("runs") / name
    group = name.split("-")[-1]
    seed = int(group[1])
    out = Path("ball02/results") / ("seed" + str(seed)) / group[0]
    out.mkdir(parents=True, exist_ok=True)
    env = root / "env_0"
    report = json.loads((root / "result.json").read_text())
    official = json.loads((env / "result.json").read_text())
    assert (
        official["valid"]
        and official["seed"] == seed
        and official["mode"] == "realtime"
    )
    assert official["task_id"] == "BASKET-RECOVER-01"
    assert official["episode_id"] and report["control_hz"] == 20
    assert not any(v["error"] or v["dropped"] for v in official["videos"].values())
    events = list(map(json.loads, (env / "events.jsonl").read_text().splitlines()))
    trace = list(map(json.loads, (root / "trace.jsonl").read_text().splitlines()))
    assert trace[-1] == dict(channel="closed", errors=[], drops=0)
    data = [r for r in trace if r["channel"] == "agent"]
    orders = [r for r in trace if r["channel"] == "send"]
    accepted = [r for r in events if r["type"] == "action_chunk_accepted"]
    done = {
        r["chunk_id"]: r["sim_time_s"]
        for r in events
        if r["type"] == "action_chunk_completed"
    }
    assert 0 <= len(orders) - len(accepted) <= 1
    assert [r["version"] for r in orders] == sorted(r["version"] for r in orders)
    for i, cmd in enumerate(accepted):
        request = orders[i]
        assert cmd["count"] == request["count"] and cmd["count"] <= 2
        if i:
            assert done[accepted[i - 1]["chunk_id"]] <= cmd["sim_time_s"] + 1e-6
        request.update(
            start=cmd["sim_time_s"],
            end=done.get(cmd["chunk_id"]),
            targets=[a["values"] + [a["gripper_width_m"]] for a in cmd["actions"]],
        )
    state = [
        [
            r["sim_time_s"],
            r["joint_pos"],
            [r["entity_positions"][f"ball{i}"] for i in range(5)],
        ]
        for r in events
        if r["type"] == "state"
    ]
    changes = json.loads(
        next((env / "episodes").glob("*/episode_metrics.json")).read_text()
    )["anytime_progress"]["events"]
    timing = report["realtime_timing"]
    counts = Counter(r["type"] for r in events)
    ages = [
        round((r["sim"] - r["capture"]) * 1000)
        for r in trace
        if r["channel"] == "observe" and r["fresh"]
    ]
    costs = {}
    if Path(str(root) + ".cpu").exists():
        wall, user, system, rss = map(
            float, Path(str(root) + ".cpu").read_text().split()
        )
        stats = [
            line.split(",")
            for line in Path(str(root) + ".gpu").read_text().splitlines()[1:]
            if line.count(",") == 2
        ]
        costs = dict(
            client_wall_s=wall,
            client_cpu_s=round(user + system, 2),
            rss_kib=rss,
            gpu_peak_mib=max(int(x[2].split()[0]) for x in stats),
            gpu_mean_pct=round(np.mean([int(x[1].split()[0]) for x in stats]), 1),
        )
    bundle = dict(
        source=name,
        events=data,
        orders=orders,
        state=state,
        progress=changes,
        timing=timing,
        counts=counts,
        costs=costs,
        ages=ages,
    )
    (out / "result.json").write_text(json.dumps(official, indent=2) + "\n")
    with gzip.open(out / "evidence.json.gz", "wt") as f:
        json.dump(bundle, f)
    print(
        name, official["final_score"], counts["action_buffer_underrun"], len(accepted)
    )


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        extract(arg)
