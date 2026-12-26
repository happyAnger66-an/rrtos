"""Recompute headline outcomes from archived official results and receipts."""

import gzip
import json
import statistics
import sys
from collections import Counter
from pathlib import Path


def pct(values):
    if not values:
        return [None, None]
    x = sorted(values)
    return [round(statistics.median(x), 2), x[int(0.95 * len(x) + 0.999999) - 1]]


def read(path):
    result = json.loads((path / "result.json").read_text())
    with gzip.open(path / "evidence.json.gz") as f:
        evidence = json.load(f)
    return result, evidence


def row(path):
    r, b = read(path)
    assert r["valid"] and r["seed"] == int(path.parent.name[-1])
    m = r["task_result"]["metrics"]
    assert m["recovered_count"] <= m["caught_count"] <= m["released_count"] <= 5
    assert len(m["recovered_ids"]) == m["recovered_count"]
    assert r["final_score"] == sum(m[f"score_R{i}"] for i in range(1, 5))
    counts = Counter(x["event"] for x in b["events"])
    commands = [a for a in b["orders"] if "start" in a]
    gaps = [
        round((y["start"] - x["end"]) * 1000) for x, y in zip(commands, commands[1:])
    ]
    assert min(gaps) >= 0
    assert all(y["version"] >= x["version"] for x, y in zip(commands, commands[1:]))
    changes = []
    for j, item in enumerate(b["events"]):
        if item["event"] not in ("brake", "revise"):
            continue
        plan = next(
            (
                v
                for v in b["events"][j + 1 :]
                if v["event"] in ("plan", "ready", "lost")
            ),
            None,
        )
        order = None
        if plan and plan["event"] == "plan":
            order = next((a for a in commands if a["version"] == plan["version"]), None)
        changes.append(
            dict(
                trigger=item["t"],
                decision_to_accept_ms=round(1000 * (order["start"] - item["t"]))
                if order
                else None,
                frame_to_accept_ms=round(1000 * (order["start"] - item["evidence"]))
                if order
                else None,
            )
        )
    return dict(
        source=b["source"],
        released=m["released_count"],
        caught=m["caught_count"],
        recovered=m["recovered_count"],
        missed=m["missed_count"],
        ids=m["recovered_ids"],
        R=[int(m[f"subtask_R{i}"]) for i in range(1, 5)],
        score=r["final_score"],
        success=int(r["outcome"] == "success"),
        sim_s=round(r["sim_time_s"], 2),
        wall_s=round(r["wall_time_s"], 2),
        commands=len(commands),
        alerts=sum(len(b["timing"][key]["incidents"]) for key in ("image", "clock")),
        rejected=r["rejected_replies"],
        limit=r["out_of_limit_count"],
        loss=counts["lost"],
        resume=counts["resume"],
        closures=counts["close"],
        carry=counts["carry"],
        edits=changes,
        gap_ms=pct(gaps),
        age_ms=pct(b["ages"]),
        underruns=b["counts"].get("action_buffer_underrun", 0),
        **b["costs"],
    )


def main(root):
    results = {}
    for mode in "ABC":
        cases = [row(root / f"seed{i}" / mode) for i in (1, 2, 3)]
        total = {
            key: sum(case[key] for case in cases)
            for key in (
                "released",
                "caught",
                "recovered",
                "missed",
                "success",
                "alerts",
                "rejected",
                "limit",
                "closures",
                "carry",
                "loss",
                "resume",
                "underruns",
            )
        }
        total["catch_rate"] = total["caught"] / total["released"]
        total["success_rate"] = total["success"] / 3
        total["mean_score"] = sum(case["score"] for case in cases) / 3
        total["R"] = [sum(values) for values in zip(*(case["R"] for case in cases))]
        total["edits"] = sum(len(case["edits"]) for case in cases)
        total["decision_to_accept_ms"] = pct(
            [
                e["decision_to_accept_ms"]
                for case in cases
                for e in case["edits"]
                if e["decision_to_accept_ms"] is not None
            ]
        )
        results[mode] = dict(total=total, cases=cases)
    a, c = results["A"], results["C"]
    wins = sum(x["caught"] < y["caught"] for x, y in zip(a["cases"], c["cases"]))
    print(
        json.dumps(
            dict(
                results=results,
                catch_gate=wins >= 2
                and c["total"]["catch_rate"] - a["total"]["catch_rate"] >= 0.2 - 1e-12
                and c["total"]["caught"] >= a["total"]["caught"],
                task_gate=c["total"]["success"] > a["total"]["success"],
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
