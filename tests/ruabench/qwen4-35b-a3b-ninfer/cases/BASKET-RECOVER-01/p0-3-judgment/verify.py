"""Post-run replay of frozen commands and archived model outputs on the 5090."""

import json
from pathlib import Path
import numpy as np
from l3_client import Frozen
from l3_motion import parse, compile_plan, pose, LO, HI, VELOCITY, ACCEL
from checks import waypoint

root = Path(__file__).parent / "results"


def read(p):
    return json.loads(p.read_text())


v = root / "validation"
robot = read(v / "initial.json")
cal = read(v / "calibration.json")
cmd = np.array(read(v / "commands.json"))
assert np.allclose(cmd, compile_plan(cal["points"], robot, cal["offset"]))
assert len(cmd) == cal["sent_points"] == 23
q = cmd[:, :7]
assert np.all((LO <= q) & (q <= HI))
dq = np.diff(np.vstack([robot["positions"], q]), axis=0) * 20
assert abs(dq).max() <= VELOCITY
assert (
    abs(np.diff(np.vstack([np.zeros(7), dq, np.zeros(7)]), axis=0)).max() * 20 <= ACCEL
)
for start, end, count in cal["batches"]:
    assert abs(end - start - count * 0.05) < 1e-6
driver = Frozen()
p, r = pose(robot["positions"], robot["base_pose"])
plans = []
for points in [
    cal["points"],
    [waypoint(650, p, r, 1), waypoint(1100, p, r, 0), waypoint(1250, p, r, 1)],
]:
    rows = parse(json.dumps(points), "stop", 2000)
    plan = compile_plan(rows, robot, 2)
    plans.append(plan)
    for i in range(0, len(plan), 2):
        driver.batch = plan[i : i + 2]
        for pixel in [0, 255]:
            obs = dict(control_hz=20, image=np.full((24, 24, 3), pixel))
            assert driver.predict(obs) == plan[i : i + 2]
assert not np.allclose(plans[0], plans[1])
assert plans[0][14][-1] != plans[1][14][-1]
for path in [v / "seed0", *(root / f"seed{i}" for i in (1, 2, 3))]:
    for w in (path / "l3").glob("window*"):
        d, m = read(w / "decision.json"), read(w / "model.json")
        stream = (w / "stream.txt").read_text()
        assert stream.count("data: [DONE]") == 1
        assert len(set(d["times"])) == 3 and m["usage"]["completion_tokens"] <= 512
        try:
            pts = parse(m["text"], m["finish"], d["limit"])
        except ValueError as exc:
            assert d["status"] == str(exc) and not (w / "commands.json").exists()
        else:
            assert pts == d["points"]
print("Calibration and frozen image replay passed. All archived decisions verified.")
