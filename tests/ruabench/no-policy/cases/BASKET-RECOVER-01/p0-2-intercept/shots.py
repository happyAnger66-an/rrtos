"""Per-shot postmortem. Never infer individual official catches from the gap."""

import csv
import sys
from pathlib import Path
from report import read


def shots(root):
    for folder in sorted(root.glob("seed[123]/[ABC]")):
        r, b = read(folder)
        metrics = r["task_result"]["metrics"]
        for i in range(metrics["released_count"]):
            start = 3 + 10 * i
            positions = {
                round(t, 2): p[i] for t, q, p in b["state"] if start <= t < start + 10
            }
            events = [e for e in b["events"] if start <= e["t"] < start + 10]

            def first(kind):
                return next((e for e in events if e["event"] == kind), {})

            def stamp(kind):
                return first(kind).get("t", "")

            speed = (positions[start + 1.5][1] - positions[start + 1][1]) / 0.5
            recovered = "ball" + str(i) in metrics["recovered_ids"]
            if recovered:
                reason = "入篮"
            elif not first("track"):
                reason = "未建轨"
            elif not first("plan"):
                reason = "无可用计划"
            elif not first("close"):
                reason = "未闭合"
            elif not first("verify"):
                reason = "回合结束前未复核"
            elif not first("carry"):
                reason = "夹持复核未通过或篮口不可用"
            else:
                reason = "搬运后未计入篮"
            yield dict(
                seed=r["seed"],
                mode=folder.name,
                ball=i + 1,
                vy_m_s=round(speed, 3),
                track_s=stamp("track"),
                plan_s=stamp("plan"),
                lost_s=stamp("lost"),
                edits=sum(v["event"] in ("brake", "revise") for v in events),
                close_s=stamp("close"),
                gap_m=first("verify").get("gap", ""),
                carry_s=stamp("carry"),
                recovered=int(recovered),
                diagnosis=reason,
            )


if __name__ == "__main__":
    rows = list(shots(Path(sys.argv[1])))
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
