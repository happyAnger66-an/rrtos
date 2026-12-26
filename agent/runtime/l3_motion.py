"""L3 open-loop timed Cartesian commands. All internal lengths are metres."""

import json
import math
import numpy as np
from scipy.spatial.transform import Rotation

STEP = 0.05
# Conservative simulation envelope, inherited Panda joint ranges and software caps.
LO = np.array([-2.88, -1.74, -2.88, -3.05, -2.88, 0, -2.88])
HI = np.array([2.88, 1.74, 2.88, -0.09, 2.88, 3.73, 2.88])
VELOCITY, ACCEL = 2.0, 10.0


def parse(text, finish, limit):
    if finish != "stop":
        raise ValueError("incomplete:" + str(finish))
    try:
        points = json.loads(text)
    except (ValueError, TypeError):
        raise ValueError("json") from None
    if points == []:
        raise ValueError("abstain")
    if not isinstance(points, list) or not 2 <= len(points) <= 12:
        raise ValueError("count")
    last = closures = 0
    opened = 1
    for row in points:
        if (
            not isinstance(row, list)
            or len(row) != 9
            or not all(
                type(v) in (float, int) and abs(v) < 1e9 and math.isfinite(v)
                for v in row
            )
        ):
            raise ValueError("shape")
        t, g = row[0], row[-1]
        if not last < t <= limit or t % 50:
            raise ValueError("time")
        if abs(np.linalg.norm(row[4:8]) - 1) > 0.01000001:
            raise ValueError("orientation")
        closures += int(g == 0 and opened == 1)
        if g not in (0, 1) or closures > 1:
            raise ValueError("grip")
        last, opened = t, g
    return points


def rot(q):
    return Rotation.from_quat(np.roll(q, -1))


def kin(q):
    m = np.eye(4)
    axes = []
    origins = []
    for a, d, k, t in zip(
        [0, 0, 0, 0.0825, -0.0825, 0, 0.088, 0],
        [0.333, 0, 0.316, 0, 0.384, 0, 0, 0.107],
        [0, -1, 1, 1, -1, 1, 1, 0],
        list(q) + [-math.pi / 4],
    ):
        c, s = math.cos(t), math.sin(t)
        u, v = 1 - abs(k), k
        m = m @ np.array(
            [
                [c, -s, 0, a],
                [s * u, c * u, -v, -d * v],
                [s * v, c * v, u, d * u],
                [0, 0, 0, 1],
            ]
        )
        axes.append(m[:3, 2])
        origins.append(m[:3, 3])
    return m, np.array(axes[:7]), np.array(origins)


def solve(q, p, r):
    for _ in range(14):
        m, axes, links = kin(q)
        dx = p - m[:3, 3]
        dr = Rotation.from_matrix(r @ m[:3, :3].T).as_rotvec()
        if np.linalg.norm(dx) < 0.00015 and np.linalg.norm(dr) < 0.001:
            return q, links
        jac = np.vstack([np.cross(axes, m[:3, 3] - links[:7]).T, axes.T])
        dq = jac.T @ np.linalg.solve(jac @ jac.T + 0.000025 * np.eye(6), np.r_[dx, dr])
        q = np.clip(q + np.clip(dq, -0.16, 0.16), LO, HI)
    raise ValueError("ik")


def guard(links, r):
    # Coarse self-clearance at non-neighbouring link origins, plus gripper corners.
    for j in range(4, 8):
        if np.min(np.linalg.norm(links[: j - 3] - links[j], axis=1)) < 0.095:
            raise ValueError("self_clearance")
    tips = (
        links[-1]
        + np.array([[x, y, 0.113] for x in (-0.012, 0.012) for y in (-0.05, 0.05)])
        @ r.T
    )
    if min(tips[:, 2].min(), links[:, 2].min()) < 0.8:
        raise ValueError("table")


def pose(q, base):
    m = kin(q)[0]
    b = rot(base["orientation_wxyz"])
    return b.apply(m[:3, 3]) + base["position_m"], b * Rotation.from_matrix(m[:3, :3])


def compile_plan(rows, robot, elapsed_ticks):
    base = robot["base_pose"]
    b = rot(base["orientation_wxyz"]).as_matrix()
    q = np.array(robot["positions"])
    p, r = pose(q, base)
    grip = float(robot["state"]["finger_gap"] > 0.04) * 0.08
    plan = []
    index = elapsed_ticks
    for row in rows:
        end = int(row[0] // 50)
        count = end - index
        if count <= 0:
            raise ValueError("expired")
        goal = np.array(row[1:4]) * 0.001
        attitude = rot(row[4:8])
        turn = (r.inv() * attitude).as_rotvec()
        for j in range(1, count + 1):
            u = j / count
            u = u * u * (3 - 2 * u)
            xyz = p + (goal - p) * u
            R = (r * Rotation.from_rotvec(u * turn)).as_matrix()
            q, links = solve(q, b.T @ (xyz - base["position_m"]), b.T @ R)
            guard(links @ b.T + base["position_m"], R)
            if j == count:
                grip = row[8] * 0.08
            plan.append([*q, grip])
        index, p, r = end, goal, attitude
    joints = np.array(plan)[:, :7]
    dq = np.diff(np.vstack([robot["positions"], joints]), axis=0) / STEP
    if np.max(abs(dq)) > VELOCITY:
        raise ValueError("velocity")
    if (
        np.max(abs(np.diff(np.vstack([np.zeros(7), dq, np.zeros(7)]), axis=0)))
        > ACCEL * STEP
    ):
        raise ValueError("acceleration")
    return plan


def check_send(now, due, deadline, active, session, expected):
    if not active or session != expected:
        raise ValueError("inactive")
    if now >= deadline or now - due > 0.100001:
        raise ValueError("late")
