"""Copy public inputs, audit request hashes, then isolate runner from archive."""

import json, shutil
from pathlib import Path
from geometry import state, ctx
from l3_replay import packet, groups, digest
from l3_motion import parse, compile_plan
import numpy as np

# Clicked on the top rim from basket.png; order TL TR BR BL, 640x480.
corners = [
    [[177, 258], [261, 258], [256, 281], [162, 281]],
    [[174, 257], [260, 257], [255, 280], [161, 280]],
    [[192, 260], [276, 260], [274, 283], [180, 283]],
]


def center(i):
    a, b, c, d = np.c_[corners[i - 1], np.ones(4)]
    v = np.cross(np.cross(a, c), np.cross(b, d))
    return v[:2] / v[2]


def check():
    import hashlib
    from geometry import root, read

    for l in (root / "SHA256SUMS").read_text().splitlines():
        h, name = l.split()
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == h
    bad = [
        ("[[1]]", "stop"),
        ("[]", "stop"),
        ("[]", "length"),
        (json.dumps([[-50, 1, 1, 1, 1, 0, 0, 0, 1]] * 2), "stop"),
    ]
    for text, why in bad:
        try:
            parse(text, why, 2000)
        except ValueError:
            continue
        raise AssertionError()
    robot = read(state(1, 1) / "decision.json")["robot"]
    for off in [0, 25]:
        try:
            compile_plan([[1000, 9999, 900, 900, 1, 0, 0, 0, 1]], robot, off)
        except ValueError as e:
            assert str(e) == ("ik" if not off else "expired")
        else:
            raise AssertionError()
    ids = {}
    for i in range(1, 4):
        for j in range(1, 4):
            w = state(i, j)
            public = ctx(w)
            assert set(public) == set(
                "camera times_s state_s base q hand quaternion gap budget_ms".split()
            )
            assert set(public["camera"]) <= set(
                "width height intrinsic_matrix pose_convention pose_frame depth_type depth_units depth_enabled pose frame_id sim_time_s".split()
            )
            assert (
                len(public["times_s"]) == 3
                and public["camera"]["pose"] == ctx(state(i, 1))["camera"]["pose"]
            )
            key = digest((w / "input.png").read_bytes())[:12]
            dest = Path("inputs") / key
            dest.mkdir(parents=True)
            for name in ("input.png", "prompt.txt"):
                shutil.copy(w / name, dest)
            ids[key] = [i, j]
            for g in groups:
                assert json.dumps(packet(dest, g)) == json.dumps(packet(w, g))
    Path("mapping.json").write_text(json.dumps(ids))
    print("Archive, guards, 99 request byte comparisons passed")


if __name__ == "__main__":
    check()
