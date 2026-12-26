"""Post-hoc scoring; never modifies responses. Descriptive columns marked diag."""

import csv, math, time
from geometry import (
    Path,
    read,
    json,
    gzip,
    np,
    state,
    events,
    ctx,
    ball,
    Cam,
    parse,
    rot,
)
from prepare import center
from l3_motion import compile_plan
from l3_replay import groups, digest, packet


def num(v, n):
    return (
        isinstance(v, list)
        and len(v) == n
        and all(type(x) in (int, float) and math.isfinite(x) for x in v)
    )


def valid(v):
    return num(v, 2) and 0 <= v[0] < 640 and 0 <= v[1] < 480


def err(x, y):
    return round(float(np.linalg.norm(np.subtract(x, y))), 3)


def unpack(m):
    if m["finish"] != "stop":
        return None, None
    s = m["text"].strip()
    try:
        raw = json.loads(s)
    except ValueError:
        raw = None
    try:
        v = json.loads(s.removeprefix("```json").removesuffix("```").strip())
    except ValueError:
        return raw, None
    if isinstance(v, dict) and len(v) == 1:
        v = next(iter(v.values()))
    while isinstance(v, list) and len(v) == 1:
        v = v[0]
    if isinstance(v, dict):
        if "point_2d" in v:
            v = v["point_2d"]
        elif "u" in v:
            v = [v["u"], v["v"]]
    return raw, v


def write(name, items):
    with open(name + ".csv", "w") as f:
        w = csv.DictWriter(
            f, list(dict.fromkeys(k for row in items for k in row)), lineterminator="\n"
        )
        w.writeheader()
        w.writerows(items)


def fit(t, p, delta):
    return np.array(p[-1]) + delta * np.polyfit(np.subtract(t, t[-1]), p, 1)[0]


def plan(m, d, ev, j):
    row = {}
    raw, _ = unpack(m)
    row["array9"] = (
        isinstance(raw, list) and 2 <= len(raw) <= 12 and all(num(x, 9) for x in raw)
    )
    if row["array9"]:
        row["first_ms"] = raw[0][0]
    try:
        pts = parse(m["text"], m["finish"], d["limit"])
    except ValueError as ex:
        return dict(row, status=str(ex))
    t = d["t0"]
    ticks = (
        math.ceil(((d["state_s"] - t) * 1000 + m["build_ms"] + m["http_ms"]) / 50) + 2
    )
    row.update(status="valid", margin_ms=pts[0][0] - ticks * 50)
    for name, n in [("zero", 0), ("budget", ticks)]:
        start = time.perf_counter()
        try:
            compile_plan(pts, d["robot"], n)
        except ValueError as ex:
            row[name] = str(ex)
        else:
            row[name] = "pass"
        row[name + "_ms"] = round(1000 * (time.perf_counter() - start), 3)
    row["overrun"] = row["budget_ms"] > 100
    for k, p in enumerate(pts):
        if p[-1] == 0:
            when = t + p[0] / 1000
            target = ball(ev, j, when)
            grip = p[1:4] + rot(p[4:8]).apply([0, 0, 100])
            row.update(
                close_s=round(when, 3),
                release=any(x[-1] == 1 for x in pts[k + 1 :]),
                grip_mm=grip.round(2).tolist(),
            )
            if target is not None:
                row["miss_mm"] = err(grip, target)
            break
    return row


def main():
    ids = read(Path("mapping.json"))
    assert len(ids) == 9
    allrows = []
    vision = []
    pred = []
    summary = {}
    for key, (i, j) in ids.items():
        w = state(i, j)
        d = read(w / "decision.json")
        c = ctx(w)
        cam = Cam(c)
        ts = c["times_s"]
        ev = events(i)
        ps = [ball(ev, j, t) for t in ts]
        uv = [cam.pix(p)[0] for p in ps]
        vis = dict(
            seed=i,
            ball=j,
            truth_uv=[x.round(2).tolist() for x in uv],
            truth_xy=ps[-1][:2].round(2).tolist(),
            height_err=err(cam.world(uv[-1]), ps[-1]),
        )
        diag = {}
        for g in groups:
            with gzip.open("blind/responses/" + key + "_" + g + ".json.gz") as f:
                m = json.load(f)
            payload = packet(w, g)
            assert digest(json.dumps(payload).encode()) == m["sha"]
            assert (
                m["usage"]["completion_tokens"] <= payload["max_tokens"]
                and sum(l.strip() == "data: [DONE]" for l in m["stream"]) == 1
            )
            row = dict(
                seed=i,
                ball=j,
                group=g,
                finish=m["finish"],
                tokens=m["usage"]["completion_tokens"],
                cached=m["timings"]["cache_n"],
                build_ms=m["build_ms"],
                ttft_ms=m["ttft_ms"],
                http_ms=m["http_ms"],
            )
            raw, v = unpack(m)
            diag[g] = v
            if g in "ABCD":
                row.update(plan(m, d, ev, j))
            else:
                if g == "F1":
                    ok = (
                        num(raw, 9)
                        and raw[0] == 600
                        and raw[-1] == 1
                        and err(raw[1:4], np.array(c["hand"]) * 1000 + [20, -10, 0])
                        <= 1
                        and abs(np.linalg.norm(raw[4:8]) - 1) < 0.01
                        and np.degrees(
                            (rot(raw[4:8]).inv() * rot(c["quaternion"])).magnitude()
                        )
                        <= 1
                    )
                elif g == "M1":
                    ok = (
                        isinstance(raw, list)
                        and len(raw) == 2
                        and all(num(x, 2) for x in raw)
                    )
                elif g == "S1":
                    ok = valid(raw)
                elif g == "S2":
                    ok = num(raw, 2)
                else:
                    ok = (
                        isinstance(raw, list)
                        and len(raw) == 3
                        and all(x is None or valid(x) for x in raw)
                    )
                row["status"] = "valid" if ok else "invalid"
                row["diag"] = json.dumps(v)
            allrows.append(row)
        a, b = diag["V1"], diag["M2"]
        if not isinstance(a, list) or len(a) != 3:
            a = [None] * 3

        def downward(u):
            return cam.R.apply([(u[0] - 320) / cam.f, (240 - u[1]) / cam.f, -1])[2] < 0

        def triple(x):
            return isinstance(x, list) and len(x) == 3 and all(valid(y) for y in x)

        vis.update(
            v1=a,
            m2=b,
            v2=diag["V2"],
            v2_reject=diag["V2"] == [None] * 3,
            v2_motion=triple(diag["V2"]) and diag["V2"][0] != diag["V2"][2],
            paired=triple(a) and triple(b) and a[2][0] > a[0][0] and b[2][0] < b[0][0],
        )
        assert uv[-1][0] > uv[0][0]
        for k in range(3):
            if valid(a[k]):
                vis["px" + str(k)] = err(a[k], uv[k])
                vis["hit" + str(k)] = vis["px" + str(k)] <= cam.pix(ps[k])[1]
                e = min(ev, key=lambda r: abs(r["sim_time_s"] - ts[k]))
                vis["decoy" + str(k)] = any(
                    err(a[k], cam.pix(np.array(p) * 1000)[0])
                    <= cam.pix(np.array(p) * 1000)[1]
                    for label, p in e["entity_positions"].items()
                    if label.startswith("decoy_ball")
                )
        if valid(diag["S1"]):
            vis["basket_px"] = err(diag["S1"], center(i))
        direct = diag["S2"]
        if num(direct, 2):
            vis.update(s2=direct, s2_mm=err(direct, ps[-1][:2]))
        if valid(a[-1]) and downward(a[-1]):
            last = cam.world(a[-1])[:2]
            vis.update(g1=last.round(2).tolist(), g1_mm=err(last, ps[-1][:2]))
        vision.append(vis)
        for k, delta in enumerate([0.5, 0.8]):
            truth = ball(ev, j, ts[-1] + delta)[:2]
            seq = diag["M1"]
            model = seq[k] if isinstance(seq, list) and len(seq) == 2 else None
            p = dict(
                seed=i,
                ball=j,
                horizon=int(delta * 1000),
                truth=truth.round(2).tolist(),
                m1=model,
                reference_fit=err(fit(ts, ps, delta)[:2], truth),
                reference_hold=err(ps[-1][:2], truth),
            )
            if num(model, 2):
                p["m1_mm"] = err(model, truth)
            if num(direct, 2):
                p["s2_hold"] = err(direct, truth)
            if "g1" in vis:
                p.update(g1_hold=err(last, truth))
            if triple(a) and all(downward(u) for u in a):
                xy = [cam.world(u)[:2] for u in a]
                p.update(g1_fit=err(fit(ts, xy, delta), truth))
            pred.append(p)
    write("scores", allrows)
    write("vision", vision)
    write("prediction", pred)
    for g in groups:
        rows = [r for r in allrows if r["group"] == g]
        summary[g] = {
            key: np.round(np.percentile([r[key] for r in rows], [50, 95]), 2).tolist()
            for key in ("tokens", "build_ms", "ttft_ms", "http_ms", "cached")
        }
        print(
            g,
            sum(r["status"] == "valid" for r in rows),
            summary[g]["http_ms"],
            summary[g]["tokens"],
            summary[g]["cached"],
        )
    Path("latency.json").write_text(json.dumps(summary, indent=2))
    for label, series, fields in [
        ("vision", vision, "px0 px1 px2 basket_px s2_mm g1_mm height_err"),
        ("500", pred[::2], "m1_mm s2_hold g1_hold g1_fit reference_fit reference_hold"),
        (
            "800",
            pred[1::2],
            "m1_mm s2_hold g1_hold g1_fit reference_fit reference_hold",
        ),
    ]:
        for field in fields.split():
            x = [r[field] for r in series if field in r]
            print(
                label,
                field,
                len(x),
                np.percentile(x, [50, 95]).round(2) if x else None,
                [sum(v <= t for v in x) for t in [20, 50, 100]],
            )


if __name__ == "__main__":
    main()
