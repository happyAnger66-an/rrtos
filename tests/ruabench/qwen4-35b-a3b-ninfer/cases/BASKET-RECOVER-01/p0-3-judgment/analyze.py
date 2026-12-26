"""Run only after the official episodes. Ground truth never reaches the client."""

import csv, gzip, json, os, shutil
from pathlib import Path
import numpy as np
from l3_motion import compile_plan, rot, parse

read = lambda path: json.loads(path.read_text())
out = Path("ball03/results")
root = Path("runs")
prefix = os.getenv("PREFIX", "l3v3")
keys = "t_ms x_mm y_mm z_mm qw qx qy qz grip".split()


def load_states(run):
    return [
        s
        for s in map(json.loads, (run / "env_0/events.jsonl").open())
        if s["type"] == "state"
    ]


def archive(run, dest):
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copytree(run / "l3", dest / "l3", dirs_exist_ok=True)
    for name in ("env_0/result.json", "env_0/video/frames.jsonl"):
        shutil.copy(run / name, dest)
    for suffix in ("cpu", "gpu"):
        shutil.copy(str(run) + "." + suffix, dest / ("resource." + suffix))
    with gzip.open(dest / "events.jsonl.gz", "wb") as f:
        f.write((run / "env_0/events.jsonl").read_bytes())


def diagnostic(m, d):
    # Named fields are examined offline only. Never reconstruct truncated answers.
    if d["status"] == "time":
        return json.loads(m["text"])
    if "points" in d:
        return d["points"]
    if d["status"] == "count" and isinstance(json.loads(m["text"]), dict):
        try:
            return parse(
                json.dumps(json.loads(m["text"])["waypoints"]), m["finish"], d["limit"]
            )
        except (KeyError, ValueError):
            pass
    if d["status"] == "shape":
        try:
            rows = json.loads(m["text"])
            return parse(
                json.dumps([[item[k] for k in keys] for item in rows]),
                m["finish"],
                d["limit"],
            )
        except (TypeError, ValueError, KeyError):
            pass
    return []


def main():
    out.mkdir(exist_ok=True)
    for name in ["tests.log", "frozen.sha", "matrix.log"]:
        shutil.copy("ball03/" + name, out / (name.replace(".log", ".txt")))
    cal = root / "probe4-A0"
    check = out / "validation"
    check.mkdir(exist_ok=True)
    for name in ["calibration.json", "commands.json", "initial.json"]:
        shutil.copy(cal / "l3" / name, check)
    c = read(check / "calibration.json")
    g = [
        [s["sim_time_s"], round(sum(s["joint_pos"][7:]) * 1000, 3)]
        for s in load_states(cal)
        if s["sim_time_s"] <= 2
    ]
    (check / "gap_mm.json").write_text(json.dumps(g))
    assert c["status"] == "completed" and c["error_mm"] <= 10 and c["error_deg"] <= 5
    assert g[0][1] > 70 and min(v for _, v in g) < 2 and g[-1][1] > 70
    archive(root / "probe5-A0", check / "seed0")
    rows = []
    for i in [1, 2, 3]:
        run = root / f"{prefix}-A{i}"
        dest = out / f"seed{i}"
        archive(run, dest)
        r = read(dest / "result.json")
        metrics = r["task_result"]["metrics"]
        assert r["valid"] and int(r["seed"]) == i
        states = load_states(run)
        print(
            i,
            r["outcome"],
            r["final_score"],
            metrics,
            r["sim_time_s"],
            r["wall_time_s"],
        )
        wins = sorted((dest / "l3").glob("window*"))
        assert len(wins) == metrics["released_count"]
        for w in wins:
            d = read(w / "decision.json")
            m = read(w / "model.json")
            assert len(set(d["times"])) == 3
            pts = diagnostic(m, d)
            a = dict(
                seed=i,
                ball=d["window"],
                t0=d["t0"],
                after_s=d["after_s"],
                status=d["status"],
                finish=m["finish"],
                tokens=m["usage"]["completion_tokens"],
                build_ms=m["build_ms"],
                ttft_ms=m["ttft_ms"],
                http_ms=m["http_ms"],
                accepted_format=int("points" in d),
                sent_points=d.get("sent_points", 0),
                ik_ms=d.get("ik_ms"),
                first_margin_ms=d.get("first_margin_ms"),
                diagnostic_rows=len(pts),
                zero_wait=None,
                close_s=None,
                close_error_mm=None,
                release=None,
            )
            if pts:
                try:
                    compile_plan(pts, d["robot"], 0)
                except ValueError as e:
                    a["zero_wait"] = str(e)
                else:
                    a["zero_wait"] = "pass"
                for j, p in enumerate(pts):
                    if p[-1] == 0:
                        t = d["t0"] + p[0] / 1000
                        a.update(
                            close_s=round(t, 3),
                            release=any(x[-1] == 1 for x in pts[j + 1 :]),
                        )
                        s = min(states, key=lambda s: abs(s["sim_time_s"] - t))
                        ball = np.array(
                            s["entity_positions"]["ball" + str(d["window"] - 1)]
                        )
                        if (
                            abs(s["sim_time_s"] - t) < 0.026
                            and ball[0] < 1
                            and ball[2] > 0.7
                        ):
                            a["close_error_mm"] = round(
                                np.linalg.norm(
                                    p[1:4]
                                    + rot(p[4:8]).apply([0, 0, 100])
                                    - 1000 * ball
                                ),
                                1,
                            )
                        break
            rows.append(a)
    with (out / "windows.csv").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    for k in ["build_ms", "ttft_ms", "http_ms", "tokens", "ik_ms", "first_margin_ms"]:
        x = [r[k] for r in rows if r[k] is not None]
        if x:
            print(k, len(x), np.percentile(x, [50, 95]))


if __name__ == "__main__":
    main()
