"""Seed 0 only. No vectors here are supplied to Qwen."""

import json
import time
import numpy as np
from scipy.spatial.transform import Rotation
from l3_motion import parse, pose, compile_plan, check_send


def waypoint(t, p, r, g):
    return [t, *list(p * 1000), *list(np.roll(r.as_quat(), 1)), g]


def calibrate(snapshot, execute, folder, initial):
    p, r = pose(initial["positions"], initial["base_pose"])
    goal = p + [0.017, 0.018, -0.02]
    target = r * Rotation.from_rotvec([0, 0, 0.105])
    rows = [waypoint(t, goal, target, g) for t, g in [(650, 1), (850, 0), (1250, 1)]]
    obs = snapshot()
    rec = dict(t0=obs["sim_time_s"], points=rows)
    execute(obs, rows, rec["t0"], 3.95, folder, rec)
    time.sleep(0.6)
    state = snapshot()["robots"]["panda"]["state"]
    rec.update(
        after=state,
        error_mm=1000 * np.linalg.norm(goal - state["hand_position"]),
        error_deg=np.rad2deg(
            (
                target.inv() * Rotation.from_quat(np.roll(state["hand_quaternion"], -1))
            ).magnitude()
        ),
    )
    (folder / "calibration.json").write_text(json.dumps(rec, indent=2))
    print("calibration", rec["status"], rec["error_mm"], rec["error_deg"], flush=True)


def validate(folder):
    initial = json.loads((folder / "initial.json").read_text())
    base = initial["base_pose"]
    q = np.array(initial["positions"])
    ref, r = pose(q, base)
    st = initial["state"]
    assert np.linalg.norm(ref - st["hand_position"]) < 0.003
    assert (
        r.inv() * Rotation.from_quat(np.roll(st["hand_quaternion"], -1))
    ).magnitude() < 0.034
    tests = []
    for j in range(6):
        target = q.copy()
        target[6] += j * 0.05
        if j > 2:
            target[0] += 0.03 * j
        xyz, R = pose(target, base)
        for sign in (1, -1):
            raw = waypoint(1000, xyz, R, 1)
            raw[4:8] = [a * sign for a in raw[4:8]]
            arm = compile_plan([raw, waypoint(1500, xyz, R, 1)], initial, 0)
            loc, rot = pose(arm[-1][:7], base)
            err = np.linalg.norm(loc - xyz) * 1000
            angle = np.rad2deg((rot.inv() * R).magnitude())
            assert err <= 3 and angle <= 2
            tests.append([err, angle])
    a = waypoint(1000, ref, r, 1)
    b = waypoint(1500, ref, r, 0)
    c = waypoint(2000, ref, r, 1)
    for item in (
        [],
        [a],
        [a, a],
        [a, b, c, [2500, *b[1:]]],
        [a, b[:-1]],
        [a, [*b[:4], 0, 0, 0, 0, 1]],
        [a, [*b[:-1], 0.5]],
        [a, [*b[:-1], float("nan")]],
        [a, [3050, *b[1:]]],
    ):
        try:
            parse(json.dumps(item), "stop", 3000)
        except ValueError:
            continue
        raise AssertionError(item)
    for text, finish in [("bad", "stop"), (json.dumps([a, b]), "length")]:
        try:
            parse(text, finish, 3000)
        except ValueError:
            continue
        raise AssertionError(text)
    for elapsed, points in [
        (20, [a, b]),
        (30, [a, b]),
        (0, [a, [1500, 9000, *b[2:]], c]),
    ]:
        try:
            compile_plan(points, initial, elapsed)
        except ValueError:
            continue
        raise AssertionError(points)
    for args in [
        (0.2, 0, 1, True, 1, 1),
        (0, 0, 1, False, 1, 1),
        (0, 0, 1, True, 1, 2),
    ]:
        try:
            check_send(*args)
        except ValueError:
            continue
        raise AssertionError(args)
    x = compile_plan([a, b, c], initial, 2)
    y = compile_plan([waypoint(1000, xyz, R, 1), waypoint(1250, xyz, R, 0)], initial, 2)
    assert not np.allclose(x[19][:7], y[19][:7])
    assert next(i for i, v in enumerate(y) if v[-1] == 0) < next(
        i for i, v in enumerate(x) if v[-1] == 0
    )
    print("A01 FK max mm,deg:", np.max(tests, axis=0))
    print("A03-A05 passed")


if __name__ == "__main__":
    import sys
    from pathlib import Path

    validate(Path(sys.argv[1]))
