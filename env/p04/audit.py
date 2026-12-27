"""Audit one completed group using the original event streams and videos."""
from pathlib import Path
import json
import sys
import cv2
import numpy as np
from report import report, lines


def read(path):
    return json.loads(path.read_text())


def video(path):
    cap = cv2.VideoCapture(str(path))
    count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    assert cap.isOpened() and count > 0, path
    for i in [0, count//2, count-1]:
        cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, img = cap.read()
        assert ok and img.std() > 1, (path, i)
    cap.release()
    return count


def domino(row):
    folder = Path(row["source"])
    trace = read(folder/"trace.json")
    assert row["seed"] in read(Path("frozen")/(row["task"]+".json"))["accepted_seeds"]
    assert np.all(np.diff(trace["steps"]) > 0)
    assert len(trace["steps"]) == row["steps"]
    assert abs(row["steps"]*trace["dt"]-row["sim"]) < 1e-5
    assert row["moving"]
    calls = trace["calls"]
    for i, call in enumerate(calls):
        assert call["index"] == i*16 and call["history"] == 4
        assert np.shape(call["normalized"]) == (16,14) and np.isfinite(call["normalized"]).all()
        if not call["dropped"]:
            assert np.shape(call["block"]) == (16,14) and np.isfinite(call["block"]).all()
        elif i != len(calls)-1:
            raise AssertionError("non-terminal cancellation")
    for i, action in enumerate(trace["actions"]):
        q = calls[i//16]["block"][i%16]
        np.testing.assert_array_equal(action["q"],np.array(q)[[0,1,2,3,4,5,12,6,7,8,9,10,11,13]])
    live = row["mode"] == "realtime"
    if live:
        assert .95 <= row["rtf"] <= 1.05 and row["wait_steps"] > 0 and row["max_gap_ms"] < 100
    else:
        assert row["wait_steps"] == 0
    events = trace["observations"]
    first_stop = next((s["t"] for s in events if s["stopped"]), None)
    first = [s for s in events if s["phase"] in ("observe","return")][:2]
    return dict(actions=len(trace["actions"]), calls=len(calls),
                longest_request_gap_ms=max(c["max_gap_ms"] for c in calls),
                waits_100ms=sum(c["end"]-c["wall"]>=.1 for c in calls),
                wait_steps=row["wait_steps"], first_contact_s=first_stop,
                max_lift_mm=1000*(max(s["target"][2] for s in events)-row["initial"][2]),
                first_wait_motion_mm=float(1000*np.linalg.norm(np.subtract(first[1]["target"],first[0]["target"]))))


def ruabench(row):
    folder = Path(row["source"])
    env = folder/"env_0"
    assert read(env/"result.json")["seed"] in (1,2,3)
    assert len(row["picks"]) == len(row["age_ms"])
    if row["mode"] == "realtime":
        assert .95 < row["sim"]/row["wall"] < 1.05
    else:
        assert not any(row["age_ms"])
    records = list(lines(folder/"decisions.jsonl"))
    for pick in row["picks"]:
        assert any(x.get("version")==pick["version"] and x.get("selected") is not None for x in records)
    return dict(views=[video(env/"video"/f"{view}.mp4") for view in ["review","wrist"]],
                calls=len(row["model_ms"]), points=row["points"], selected=row["accepted"],
                first_actions_ms=row["age_ms"])


def main(path, *runs):
    root = Path(path)
    doc = read(root/"results.json")
    assert report(runs)["summary"] == doc["summary"]
    assert len(doc["episodes"]) == 12
    out = dict(videos={}, episodes={})
    for r in doc["episodes"]:
        if r["video"] not in out["videos"]:
            out["videos"][r["video"]] = video(root/r["video"])
        out["episodes"][r["source"]] = (domino if r["task"].startswith("place_") else ruabench)(r)
    assert len(out["videos"])==6
    (root/"audit.json").write_text(json.dumps(out,indent=2))
    print("PASS", len(out["episodes"]), "episodes,",len(out["videos"]), "paired videos")


if __name__ == "__main__":
    main(*sys.argv[1:])
