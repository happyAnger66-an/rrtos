"""Run from an isolated input directory containing only RGB and public prompts."""

import base64, hashlib, io, json, sys, time, urllib.request
from pathlib import Path
from PIL import Image

URL = "http://127.0.0.1:18784/v1/chat/completions"
schema = {
    "anyOf": [
        {"type": "array", "maxItems": 0, "items": {"type": "number"}},
        {
            "type": "array",
            "minItems": 2,
            "maxItems": 12,
            "items": {
                "type": "array",
                "minItems": 9,
                "maxItems": 9,
                "items": {"type": "number"},
            },
        },
    ]
}
fmt = dict(
    type="json_schema", json_schema=dict(name="motion", strict=True, schema=schema)
)
groups = "A B C D F1 V1 V2 S1 S2 M1 M2".split()


def digest(b):
    return hashlib.sha256(b).hexdigest()


def packet(folder, g):
    prompt = (folder / "prompt.txt").read_text()
    context = json.loads(prompt.splitlines()[-1])
    photo = (folder / "input.png").read_bytes()
    if g in ("M2", "V2"):
        im = Image.open(io.BytesIO(photo))
        tiles = [im.crop((k * 640, 0, k * 640 + 640, 480)) for k in range(3)]
        for k in range(3):
            im.paste(tiles[2 - k if g == "M2" else 2], (640 * k, 0))
        buf = io.BytesIO()
        im.save(buf, format="PNG", compress_level=2)
        photo = buf.getvalue()
        if g == "M2":
            ts = context["times_s"]
            context["times_s"] = [round(ts[0] + ts[-1] - t, 6) for t in reversed(ts)]
    cap = {"A": 512, "B": 1024, "C": 512, "D": 1024, "S1": 64, "S2": 64}.get(g, 128)
    if g not in ("A", "B", "C", "D"):
        intro = "Three chronological 640x480 RGB frames tiled left to right. Coordinates are local to ONE frame. Pixel origin top left (0,0), right +u, down +v. Output only compact JSON numbers in the specified array. "
        motion = "Identify the moving ball, ignoring stationary distractors. Return its center in each frame as [[u1,v1],[u2,v2],[u3,v3]] in pixels. If no ball moves return [null,null,null]. Use null for an invisible center."
        space = "Locate the moving ball. Ball center plane world z=818 mm. Camera pose in m, quaternion wxyz, OpenGL looks along local -Z, +Y up. Times in seconds. "
        task = {
            "V1": motion,
            "M2": motion,
            "V2": motion,
            "S1": "Locate the center of the open top rim of the rectangular basket in the last frame. Return [u,v] in pixels.",
            "S2": space + "Return ball center world [x_mm,y_mm] at the LAST frame.",
            "M1": space
            + "Predict ball center world XY in mm at 500 and 800 ms AFTER the last frame. Return [[x500,y500],[x800,y800]].",
        }
        if g == "F1":
            photo = None
            prompt = (
                "Hand position is in world meters. Quaternion is wxyz. Move the hand +20 mm in world X, -10 mm in world Y, keep world Z and orientation unchanged. Arrive at 600 ms with open gripper (1). Return ONLY one JSON array [t_ms,x_mm,y_mm,z_mm,qw,qx,qy,qz,grip]. "
                + json.dumps({k: context[k] for k in ("hand", "quaternion")})
            )
        else:
            prompt = (
                intro
                + task[g]
                + " "
                + json.dumps({k: context[k] for k in ("times_s", "camera")})
            )
    content = []
    if photo:
        content.append(
            dict(
                type="image_url",
                image_url=dict(
                    url="data:image/png;base64," + base64.b64encode(photo).decode()
                ),
            )
        )
    content.append(dict(type="text", text=prompt))
    data = dict(
        model="qwen4-35b-a3b",
        temperature=0,
        max_tokens=cap,
        reasoning_effort="none",
        stream=True,
        stream_options=dict(include_usage=True),
        messages=[dict(role="user", content=content)],
    )
    if g in ("C", "D"):
        data["response_format"] = fmt
    return data


def call(data, start):
    body = json.dumps(data).encode()
    req = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    sent = time.monotonic()
    stream = []
    text = ""
    ttft = None
    finish = None
    usage = None
    timings = None
    with urllib.request.urlopen(req, timeout=90) as response:
        for raw in response:
            stream.append(raw.decode())
            if not raw.startswith(b"data:") or raw[5:].strip() == b"[DONE]":
                continue
            obj = json.loads(raw[5:])
            if obj.get("usage"):
                usage, timings = obj["usage"], obj.get("timings")
            for c in obj["choices"]:
                content = c["delta"].get("content") or ""
                if content and ttft is None:
                    ttft = round((time.monotonic() - sent) * 1000, 2)
                text += content
                finish = c.get("finish_reason") or finish
    elapsed = round((time.monotonic() - sent) * 1000, 2)
    assert finish and usage and sum(x.strip() == "data: [DONE]" for x in stream) == 1
    return dict(
        http_ms=elapsed,
        build_ms=round((sent - start) * 1000, 2),
        ttft_ms=ttft,
        finish=finish,
        usage=usage,
        timings=timings,
        sha=digest(body),
        text=text,
        stream=stream,
        prompt=data["messages"][0]["content"][-1]["text"],
    )


def probe():
    data = dict(
        model="qwen4-35b-a3b",
        temperature=0,
        max_tokens=128,
        reasoning_effort="none",
        stream=True,
        stream_options=dict(include_usage=True),
        messages=[
            dict(
                role="user",
                content=[
                    dict(
                        type="text",
                        text='Output exactly this object: {"message":"OK"}. Never output an array.',
                    )
                ],
            )
        ],
    )
    for tag in ["free", "forced"]:
        if tag == "forced":
            data["response_format"] = fmt
        r = call(data, time.monotonic())
        Path(tag + ".json").write_text(json.dumps(r))
        print(tag, r["text"])
        obj = json.loads(r["text"])
        if tag == "free":
            assert isinstance(obj, dict)
        else:
            assert isinstance(obj, list) and (
                not obj or 2 <= len(obj) <= 12 and all(len(row) == 9 for row in obj)
            )


def main():
    import gzip

    dest = Path("responses")
    dest.mkdir()
    for idx, folder in enumerate(sorted(Path("inputs").iterdir())):
        order = groups[idx:] + groups[:idx]
        for g in order:
            start = time.monotonic()
            rec = call(packet(folder, g), start)
            with gzip.open(dest / (folder.name + "_" + g + ".json.gz"), "xt") as f:
                json.dump(rec, f)
            print(
                folder.name,
                g,
                rec["finish"],
                rec["http_ms"],
                rec["usage"]["completion_tokens"],
                flush=True,
            )


if __name__ == "__main__":
    if sys.argv[1] == "probe":
        probe()
    elif sys.argv[1] == "run":
        main()
