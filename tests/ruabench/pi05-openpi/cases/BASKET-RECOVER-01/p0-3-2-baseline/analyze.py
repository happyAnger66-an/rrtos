"""Post-run metrics only. Run in ball032, place the archived l3_motion.py on PYTHONPATH."""

import gzip, json, csv, shutil
from pathlib import Path
from collections import defaultdict
import numpy as np
from l3_motion import pose

out = Path("results")
history = Path("../ball02/results")


def read(p):
    return json.loads(p.read_text())


def path(tag):
    return (
        Path("../runs")
        / (("catch32-" if tag[0] in "OR" else "paired1-") + tag)
        / "env_0"
    )


def save(p, obj):
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False))


def q(x):
    return np.percentile(x, [50, 95]).round(3).tolist() if len(x) else None


def table(p, items):
    with p.open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(items[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(items)


def first(a):
    return a[0] if a else None


def calc_chunks(policy, events, models, ep):
    cap = {}
    reply = {}
    accept = {}
    applied = defaultdict(dict)
    for v in policy:
        if v.get("episode_id") != ep:
            continue
        if v["type"] == "inference_requested":
            cap[v["request_id"]] = v
        if v["type"] == "inference_returned":
            reply[v["request_id"]] = v
    for v in events:
        if v.get("episode_id") != ep or "chunk_id" not in v:
            continue
        k = int(v["chunk_id"].split(":")[-1])
        if v["type"] == "action_chunk_accepted":
            accept[k] = v["count"]
        if v["type"] == "action_applied":
            applied[k][v["index"]] = v
    assert not (set(reply) | set(accept) | set(applied)) - set(cap)
    data = []
    end = None
    for k, v in sorted(cap.items()):
        ret = reply.get(k)
        t = v["captured_sim_time_s"]
        a = sorted(applied[k].values(), key=lambda x: x["execution_start_sim_s"])
        start = a[0]["execution_start_sim_s"] if a else None
        data.append(
            dict(
                request=k,
                capture=t,
                requested=v["sim_time_s"],
                returned=ret["sim_time_s"] if ret else None,
                client_ms=round(ret["inference_s"] * 1000, 3) if ret else None,
                model_ms=round(models[k] * 1000, 3) if models.get(k) != None else None,
                accepted=accept.get(k, 0),
                applied=len(a),
                first_index=a[0]["index"] if a else None,
                start=start,
                age_ms=round(1000 * (start - t), 2) if a else None,
                last_age_ms=round(1000 * (a[-1]["execution_start_sim_s"] - t), 2)
                if a
                else None,
                gap_ms=round(1000 * (start - end), 2)
                if a and end is not None
                else None,
            )
        )
        if a:
            end = a[-1]["action_end_sim_s"]
    return data


def gather(tag, r):
    src = path(tag)
    dest = out / f"seed{tag[1]}" / tag[0]
    dest.mkdir(parents=True, exist_ok=True)
    ep = r["episode_id"]
    policy = list(map(json.loads, (src / "policy-events.jsonl").open()))
    meta = policy[0]["metadata"]
    assert (
        meta["cameras"] == ["external", "wrist"]
        and meta["control_hz"] == 20
        and meta["episode_id"] == ep
    )
    assert meta["task_id"] == r["task_id"] and meta["instruction"] == r["instruction"]
    events = list(map(json.loads, (src / "events.jsonl").open()))
    models = src / "episodes" / ep / "model_requests.json"
    for f in [models, src / "result.json", src / "policy-events.jsonl"]:
        shutil.copy(f, dest)
    for name in ["events.jsonl", "video/frames.jsonl", "video/wrist_frames.jsonl"]:
        with gzip.open(dest / (Path(name).name + ".gz"), "wb") as f:
            f.write((src / name).read_bytes())
    times = {
        x["request_id"]: x.get("model_inference_s") for x in read(models)["requests"]
    }
    assert times and any(t and t > 0 for t in times.values())
    chunks = calc_chunks(policy, events, times, ep)
    assert chunks and all(x["accepted"] == 50 for x in chunks if x["accepted"])
    table(dest / "timing.csv", chunks)
    states = [x for x in events if x["type"] == "state"]
    close = []
    last = 0.08
    for v in events:
        if v["type"] == "action_chunk_accepted":
            for a in v["actions"]:
                assert (
                    a["kind"] == "joint_abs"
                    and len(a["values"]) == 7
                    and np.isfinite(a["values"] + [a["gripper_width_m"]]).all()
                )
    cmds = {
        v["chunk_id"]: v["actions"]
        for v in events
        if v["type"] == "action_chunk_accepted"
    }
    for v in events:
        if v["type"] == "action_applied":
            gap = cmds[v["chunk_id"]][v["index"]]["gripper_width_m"]
            if gap < 0.04 <= last:
                close.append(v["execution_start_sim_s"])
            last = gap
    ts = np.array([x["sim_time_s"] for x in states])
    xyz = []
    for x in states:
        p, R = pose(x["joint_pos"][:7], meta["robot_base_pose"])
        xyz.append(p + R.apply([0, 0, 0.1]))
    gaps = np.array([sum(x["joint_pos"][7:]) * 1000 for x in states])
    shut = ts[1:][(gaps[:-1] >= 40) & (gaps[1:] < 40)]
    m = r["task_result"]["metrics"]
    rows = []
    for j in range(m["released_count"]):
        name = f"ball{j}"
        t = 3 + 10 * j
        ps = np.array([x["entity_positions"][name] for x in states])
        idx = np.where((ts >= t) & (ts < t + 10) & (ps[:, 2] > 0.7) & (ps[:, 0] < 1))[0]
        assert len(idx) > 0
        dist = np.linalg.norm(np.array(xyz) - ps, axis=1) * 1000
        best = idx[dist[idx].argmin()]
        vy = (
            ps[np.argmin(abs(ts - t - 1.5)), 1] - ps[np.argmin(abs(ts - t - 1)), 1]
        ) * 2
        c = [float(y) for y in shut if t <= y < t + 10]
        capture = first(
            [
                a
                for a in chunks
                if a["capture"] >= ts[idx[0]] - 1e-6
                and a["capture"] < t + 10
                and a["applied"]
            ]
        )
        rows.append(
            dict(
                tag=tag,
                ball=j + 1,
                visible_s=round(ts[idx[0]], 3),
                vy=round(vy, 3),
                first_obs=round(capture["capture"], 3) if capture else None,
                first_action=capture["start"] if capture else None,
                nearest_s=round(ts[best], 3),
                nearest_mm=round(dist[best], 1),
                gap_at_nearest=round(gaps[best], 1),
                cmd_close_s=first([y for y in close if t <= y < t + 10]),
                actual_close_s=first(c),
                close_dist_mm=round(dist[np.argmin(abs(ts - c[0]))], 1)
                if c and c[0] <= ts[idx[-1]]
                else None,
                max_z_mm=round(ps[idx, 2].max() * 1000, 1),
                recovered=int(name in m["recovered_ids"]),
            )
        )
    return chunks, rows


def summarize(results):
    ms = [r["task_result"]["metrics"] for r in results]
    return dict(
        released=sum(m["released_count"] for m in ms),
        caught=sum(m["caught_count"] for m in ms),
        recovered=sum(m["recovered_count"] for m in ms),
        first3=sum(
            sum(name in m["recovered_ids"] for name in ["ball0", "ball1", "ball2"])
            for m in ms
        ),
        common=sum(min(3, m["released_count"]) for m in ms),
        success=sum(r["outcome"] == "success" for r in results),
        mean_score=round(np.mean([r["task_result"]["score"] for r in results]), 2),
        subtasks=[sum(bool(m["subtask_R" + str(i)]) for m in ms) for i in range(1, 5)],
    )


def prior(g):
    results = []
    ref = read(history / "summary.json")["results"][g]["total"]
    shots = list(csv.DictReader((history / "shots.csv").open()))
    for i in [1, 2, 3]:
        r = read(path(g + str(i)) / "result.json")
        assert r == read(history / f"seed{i}" / g / "result.json")
        assert (path(g + str(i)) / "video/review.mp4").is_file()
        results.append(r)
    stats = summarize(results)
    for k in ["released", "caught", "recovered", "success"]:
        assert stats[k] == ref[k]
    assert stats["first3"] == sum(
        int(x["recovered"]) for x in shots if x["mode"] == g and int(x["ball"]) <= 3
    )
    return stats


def main():
    out.mkdir(exist_ok=True)
    summary = {g: prior(g) for g in "ABC"}
    allshots = []
    for g in "OR":
        results = []
        total = []
        for i in [1, 2, 3]:
            tag = g + str(i)
            if not (path(tag) / "result.json").exists():
                continue
            r = read(path(tag) / "result.json")
            assert (
                r["valid"]
                and r["seed"] == i
                and r["mode"] == dict(O="offline", R="realtime")[g]
            )
            chunks, rows = gather(tag, r)
            results.append(r)
            total.extend(chunks)
            allshots.extend(rows)
            print(tag, summarize([r]), len(chunks), r["sim_time_s"], r["wall_time_s"])
        if total:
            summary[g] = summarize(results)
            summary[g]["requests"] = len(total)
            for k in [
                "client_ms",
                "model_ms",
                "age_ms",
                "last_age_ms",
                "gap_ms",
                "accepted",
                "applied",
            ]:
                a = [c[k] for c in total if c[k] is not None]
                summary[g][k] = [len(a), q(a)]
            summary[g]["steps"] = sum(x["applied"] for x in total)
            summary[g]["unmatched"] = sum(x["start"] is None for x in total)
    save(out / "summary.json", summary)
    if allshots:
        table(out / "shots.csv", allshots)


if __name__ == "__main__":
    main()
