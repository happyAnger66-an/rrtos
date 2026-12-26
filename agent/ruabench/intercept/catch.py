"""One arm, one outstanding chunk. Positions in metres, times in simulator seconds."""

import os

import numpy as np
from grasp import ik
from vision import Camera, Track


def smooth(u):
    u = np.clip(u, 0, 1)
    return u * u * (3 - 2 * u)


class Agent:
    def __init__(self, robot, group, log):
        self.group, self.log = group, log
        self.base = np.array(robot["base_pose"]["position_m"])
        self.q = np.array(robot["positions"])
        self.dq = self.q * 0
        self.cam = self.last = self.goal = None
        self.track = Track()
        self.phase = "init"
        self.version = self.used = 0
        self.path = []
        self.basket = None
        self.fault = os.getenv("TEST_SHIFT") == "1"
        self.first_bad = None
        self.prior = None
        self.lift_gap = 0

    def observe(self, r):
        depth = r["depth_frames"]["external"]
        t = r["captured_sim_time_s"]
        if self.cam is None:
            self.cam = Camera(r["cameras"]["external"], depth.shape)
            self.basket = self.cam.basket(depth)
            self.event(
                "basket", t, xy=None if self.basket is None else self.basket.tolist()
            )
        if t <= self.track.last:
            return
        sample = self.track.feed(t, self.cam.find(depth))
        if sample:
            i, s, p, v = sample
            if (
                self.fault
                and self.phase in ("pursue", "retry", "paused")
                and t - self.started > 0.12
            ):
                sample = (i, s, p + np.array([0, 0.032]), v)
                p = sample[2]
            self.last = sample

            self.event("track", t, id=i, p=p.tolist(), v=v.tolist())

    def event(self, name, t, **details):
        self.log.put(
            dict(channel="agent", event=name, t=t, version=self.version, **details)
        )

    def solve(self, xy, z):
        q = self.q.copy()
        if self.phase != "init":
            q[-1] += np.pi / 2
        q = ik(q, np.r_[xy, z] - self.base)
        q[-1] -= np.pi / 2
        if abs(q[-1]) > 2.87:
            raise ValueError("wrist limit")
        return q

    def move(self, dest, n, width=0.08):
        q = self.path[-1][0] if self.path else self.q
        for j in range(1, n + 1):
            self.path.append((q + smooth(j / n) * (dest - q), width))

    def seek(self, t):
        self.phase = "ready"
        self.event("ready", t)

    def plan(self, sample, t, hit):
        i, s, p, v = sample
        xy = p + v * (hit - s) * (1 - 0.013 * (hit - s))
        if not (-0.225 < xy[0] < 0.17 and -0.12 < xy[1] < 0.285):
            return False
        try:
            goal = self.solve(xy, 0.918)
        except ValueError:
            return False
        if np.max(abs(goal - self.q)) * 1.5 > max(0.14, (hit - t - 0.15) * 2.0):
            return False
        if self.phase == "ready":
            self.started = t
        else:
            actual = np.array(self.state["joint_pos"][:7])
            if self.prior is not None:
                dt, prev = self.prior
                motion = (actual - prev) * 0.05 / max(0.05, t - dt)
                self.dq += np.clip(motion - self.dq, -0.006, 0.006)
            self.q += np.clip(actual - self.q, -0.004, 0.004)
        self.version += 1
        self.goal, self.hit, self.xy = goal, hit, xy
        self.used, self.checked, self.bad = i, s, 0
        self.phase = "pursue"
        self.event("plan", t, id=i, xy=xy.tolist(), hit=hit, capture=s)
        return True

    def row(self, q, w):
        vel = np.clip(q - self.q, -0.102, 0.102)
        self.dq = np.clip(vel, self.dq - 0.026, self.dq + 0.026)
        self.q = self.q + self.dq
        return np.r_[self.q, w]

    def act(self, obs):
        t = obs["state_sim_time_s"]
        state = obs["robots"]["panda"]["state"]
        sample = self.last
        self.state = state
        gap = state["finger_gap"]
        if self.phase == "init":
            self.wait = self.solve([0, 0.07], 1.103)
            self.move(self.wait, 48)
            self.seek(t)
        if not self.path:
            if (
                self.phase == "ready"
                and sample
                and sample[0] > self.used
                and t - sample[1] <= 0.2
            ):
                i, s, p, v = sample
                hit = t + np.clip((0.035 - p[1]) / v[1] - (t - s), 1.47, 1.85)
                for candidate in (hit, hit - 0.15, hit + 0.2):
                    if self.plan(sample, t, round(candidate * 20) / 20):
                        break
            if self.phase == "pursue":
                i, s, p, v = sample
                delta = p + v * (self.hit - s) * (1 - 0.013 * (self.hit - s)) - self.xy
                if i != self.used or t - s > 0.201:
                    self.version += 1
                    self.event("lost", t, age=t - s)
                    self.move(self.q, 2)
                    self.phase = "paused"
                elif self.group != "A" and self.hit - t > 0.30 and s > self.checked:
                    self.checked = s
                    if abs(delta[0]) > 0.008 or abs(delta[1]) > 0.005:
                        if not self.bad:
                            self.first_bad = s
                        self.bad += 1
                    elif abs(delta[0]) < 0.004 and abs(delta[1]) < 0.0025:
                        self.bad = 0
                    if self.bad >= 2:
                        if self.group == "B":
                            self.version += 1
                            self.event(
                                "brake",
                                t,
                                evidence=self.first_bad,
                                shift=delta.tolist(),
                            )
                            self.move(self.q, 4)
                            self.phase = "retry"
                        else:
                            self.event(
                                "revise",
                                t,
                                evidence=self.first_bad,
                                shift=delta.tolist(),
                            )
                            if not self.plan(sample, t, self.hit):
                                self.move(self.q, 2)
                                self.phase = "retry"
            elif self.phase == "paused":
                if t >= self.hit - 0.3:
                    self.move(self.wait, 28)
                    self.seek(t)
                elif (
                    t - sample[1] <= 0.15
                    and np.linalg.norm(
                        sample[2] + sample[3] * (self.hit - sample[1]) - self.xy
                    )
                    < 0.045
                ):
                    self.used = sample[0]
                    self.version += 1
                    self.event("resume", t)
                    self.phase = "pursue"
            elif self.phase == "retry":
                if (
                    sample[0] != self.used
                    or t - sample[1] > 0.2
                    or not self.plan(sample, t, max(t + 0.5, self.hit))
                ):
                    self.move(self.wait, 28)
                    self.seek(t)
            if (
                self.phase == "pursue"
                and self.hit - t <= 0.171
                and t - sample[1] <= 0.201
            ):
                self.event("close", t, hand=state["hand_position"], age=t - sample[1])
                self.phase = "lift"
                self.move(self.goal, 8, 0)
            elif self.phase == "lift":
                self.lift_gap = gap
                self.event("lift", t, gap=gap, hand=state["hand_position"])
                self.move(self.solve(self.xy, 1.118), 18, 0)
                self.phase = "verify"
            elif self.phase == "verify":
                self.event("verify", t, gap=gap)
                if (
                    abs(gap - 0.036) < 0.012
                    and abs(self.lift_gap - gap) < 0.009
                    and self.basket is not None
                ):
                    drop = self.solve(self.basket, 1.085)
                    self.move(drop, 40, 0)
                    self.move(drop, 10)
                    self.event("carry", t)
                self.move(self.wait, 36)
                self.seek(t)
        rows = []
        for j in range(1 if self.phase == "pursue" and self.hit - t <= 0.255 else 2):
            if self.path:
                q, w = self.path.pop(0)
            elif self.phase == "pursue":
                # Cubic splice from current position and velocity, zero terminal speed.
                n = max(1, (self.hit - t - 0.61) * 20 - j)
                q = (
                    self.q
                    + smooth(1 / n) * (self.goal - self.q)
                    + (1 - 1 / n) ** 2 * self.dq
                )
                w = 0.08
            else:
                q, w = self.q, 0.08
            rows.append(self.row(q, w))
        self.prior = (t, np.array(state["joint_pos"][:7]))
        self.event(
            "segment",
            t,
            phase=self.phase,
            goal=self.goal.tolist() if self.goal is not None else None,
        )
        return np.array(rows)
