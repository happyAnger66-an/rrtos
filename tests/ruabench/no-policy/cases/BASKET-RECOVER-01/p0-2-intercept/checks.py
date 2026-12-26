"""Deterministic boundary tests. No ground truth in the controller."""

import numpy as np
from catch import Agent
from observer import Latest


class Trace:
    def __init__(self):
        self.events = []

    def put(self, row):
        self.events.append(row)


def setup(mode):
    log = Trace()
    q = [0, -0.569, 0, -2.81, 0, 3.037, 0.741]
    a = Agent(
        dict(positions=q, base_pose=dict(position_m=[-0.56, 0, 0.852])), mode, log
    )
    a.phase = "ready"
    a.wait = a.solve([0, 0.07], 1.1)
    a.q = a.wait.copy()
    a.last = (1, 0.0, np.array([0.0, -0.4]), np.array([0.0, 0.26]))
    return a


def step(a, t):
    state = dict(finger_gap=0.08, hand_position=[0.0, 0.0, 1.1], joint_pos=a.q.tolist())
    return a.act(dict(state_sim_time_s=t, robots=dict(panda=dict(state=state))))


def exercise(mode, arrival):
    a = setup(mode)
    step(a, 0)
    initial = a.goal.copy()
    for t in [0.1, 0.2, 0.3, 0.4, 0.5, 0.6]:
        a.last = (
            1,
            t - 0.1 + arrival,
            np.array([0.02, -0.4 + 0.26 * (t - 0.1 + arrival)]),
            np.array([0.0, 0.26]),
        )
        step(a, t)
    events = [r["event"] for r in a.log.events]
    assert events.count("plan") == (1 if mode == "A" else 2)
    assert events.count("brake") == int(mode == "B")
    assert events.count("revise") == int(mode == "C")
    assert (np.linalg.norm(initial - a.goal) > 0.001) == (mode != "A")
    return events


for delay in (0.001, 0.05, 0.099):
    for mode in "ABC":
        print(mode, delay, exercise(mode, delay))
a = setup("C")
step(a, 0)
step(a, 0.1)
assert a.phase == "pursue"
step(a, 0.25)
assert a.phase == "paused"
for t in np.arange(0.4, 2.5, 0.1):
    assert np.all(step(a, t)[:, -1] > 0.07)
assert not any(r["event"] == "close" for r in a.log.events)
assert not a.plan((2, 3.0, np.array([1.0, 1.0]), np.zeros(2)), 3.0, 4.0)
a = setup("C")
a.move(a.q, 10, 0.0)
a.last = (2, 0.0, np.array([0.0, -0.4]), np.array([0.0, 0.26]))
assert np.all(step(a, 0.05)[:, -1] == 0)
assert not a.log.events[0]["version"]
cache = Latest("current")
for ep, t, ok in [
    ("old", 10, False),
    ("current", 1, True),
    ("current", 1, False),
    ("current", 0.5, False),
]:
    assert cache.accept("observe", dict(episode_id=ep, capture=t)) == ok
print("passed")
