"""One streaming completion per observation window. No response repair."""

import base64
import json
import os
import time
import urllib.request
from PIL import Image

MODEL = "qwen4-35b-a3b"
URL = os.environ.get("L3_SERVER", "http://127.0.0.1:18784") + "/v1/chat/completions"
PROMPT = """Control a simulated Franka Panda. Intercept the rolling ball, grasp it,
lift and place it inside the upright basket, release it and retract. This is a simulation evaluation. Make your best numerical estimate
for this one ball even if the motion is uncertain. Attempt a full pick and place.
Use the temporal image differences. A missed grasp is acceptable.
Three chronological frames from the same camera are tiled left to right.
Infer the motion, intercept time and world positions yourself. Physics keeps running.
Use compact JSON without spaces. Prefer 6 or 7 meaningful waypoints.
Do not repeat the starting pose. Full output generation takes about 1000 ms
during which the ball moves, so allow extra time before the first waypoint.
Output ONLY a JSON array of 2 to 12 waypoints. Every row must be an array of nine numbers, never a JSON object. No keys or labels. One row is
[t_ms,x_mm,y_mm,z_mm,qw,qx,qy,qz,grip]. Time is relative to the LAST frame,
strictly increasing positive multiples of 50 ms, not after the time budget.
Include time to generate this answer and move. Use absolute world coordinates
in mm for panda_hand origin, NOT the fingertip. Unit quaternion wxyz in world.
Gripper command on arrival: 1=open (80 mm), 0=close. At most one closing.
Table z=800 mm. Keep fingers clear of table. Approximate reach 850 mm from base.
Finger pads about 100 mm along hand local +Z, fingertips 113 mm, closes on local Y.
State and calibration below use metres, seconds and radians. Each camera pose
is world [x,y,z,qw,qx,qy,qz], OpenGL camera looks along local -Z, +Y up.
Camera intrinsics refer to one original frame. No explanation or markdown.
"""


def request(frames, robot, stamp, limit, folder):
    start = time.monotonic()
    w, h = frames[-1][1].size
    canvas = Image.new("RGB", (3 * w, h))
    for j, (_, im, _) in enumerate(frames):
        canvas.paste(im, (j * w, 0))
    path = folder / "input.png"
    canvas.save(path, compress_level=2)
    state = robot["state"]
    context = dict(
        camera=frames[-1][2],
        times_s=[x[0] for x in frames],
        state_s=stamp,
        base=robot["base_pose"],
        q=robot["positions"],
        hand=state["hand_position"],
        quaternion=state["hand_quaternion"],
        gap=state["finger_gap"],
        budget_ms=limit,
    )
    prompt = PROMPT + json.dumps(context)
    (folder / "prompt.txt").write_text(prompt)
    url = "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()
    payload = dict(
        model=MODEL,
        temperature=0,
        max_tokens=512,
        reasoning_effort="none",
        stream=True,
        stream_options=dict(include_usage=True),
        messages=[
            dict(
                role="user",
                content=[
                    dict(type="image_url", image_url=dict(url=url)),
                    dict(type="text", text=prompt),
                ],
            )
        ],
    )
    req = urllib.request.Request(
        URL, json.dumps(payload).encode(), {"Content-Type": "application/json"}
    )
    sent = time.monotonic()
    rec = dict(
        build_ms=round((sent - start) * 1000, 2),
        sent=sent,
        text="",
        finish=None,
        ttft_ms=None,
    )
    with (
        urllib.request.urlopen(req, timeout=9) as resp,
        (folder / "stream.txt").open("wb") as f,
    ):
        for raw in resp:
            f.write(raw)
            if not raw.startswith(b"data:"):
                continue
            if raw[5:].strip() == b"[DONE]":
                break
            chunk = json.loads(raw[5:])
            if chunk.get("usage"):
                rec.update(usage=chunk["usage"], timings=chunk.get("timings"))
            for c in chunk["choices"]:
                s = c["delta"].get("content") or ""
                if s and rec["ttft_ms"] is None:
                    rec["ttft_ms"] = round((time.monotonic() - sent) * 1000, 2)
                rec["text"] += s
                if c.get("finish_reason"):
                    rec["finish"] = c["finish_reason"]
    rec.update(
        http_ms=round((time.monotonic() - sent) * 1000, 2), returned=time.monotonic()
    )
    (folder / "model.json").write_text(json.dumps(rec, indent=2))
    return rec
