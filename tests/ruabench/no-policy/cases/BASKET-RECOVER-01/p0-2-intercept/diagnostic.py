"""Inspect the first uninterrupted correction in the Seed 0 offset test."""

import json
import subprocess
import imageio_ffmpeg as ff
from PIL import Image, ImageDraw
from grasp import fk
from render import BASE, Lane, WHITE, SOFT, AMBER, MINT, label


folder = BASE / "seed0/C"
lane = Lane(folder)
events = lane.b["events"]
plans = [e for e in events if e["event"] == "plan" and 13 < e["t"] < 16]
assert len(plans) == 2
a, b = plans
change = next(e for e in events if e["event"] == "revise" and a["t"] < e["t"] <= b["t"])
accept = next(e for e in lane.b["orders"] if e["version"] == b["version"])["start"]
old, new = [e["xy"][1] * 1000 for e in plans]
samples = [
    (t, (fk(q[:7])[1, 3]) * 1000) for t, q, _ in lane.b["state"] if 13.5 <= t <= 16.5
]
end = [p for p in samples if p[0] < a["hit"]][-2:]
assert all(abs(y - new) < 5 and abs(y - old) > 20 for t, y in end)
proof = dict(
    evidence=change["evidence"],
    trigger=b["t"],
    accepted=accept,
    deadline=a["hit"],
    old_y_mm=old,
    new_y_mm=new,
    measured=end,
)
(folder / "switch.json").write_text(json.dumps(proof, indent=2) + "\n")
target = folder / "switch.mp4"
writer = ff.write_frames(
    str(target),
    (1344, 640),
    fps=20,
    codec="libx264",
    quality=None,
    output_params=["-threads", "2", "-crf", "18", "-movflags", "+faststart"],
)
writer.send(None)
for tick in range(241):
    t = 13.5 + tick // 4 * 0.05
    image = Image.new("RGB", (1344, 640), "#0f1c2b")
    d = ImageDraw.Draw(image)
    label(d, 24, 40, "C   /   受控改轨验证      Seed 0    ·    0.25×", WHITE, 27)
    label(d, 1100, 40, f"仿真  {t:05.2f} s", MINT, 24)
    idx = max(i for i, s in enumerate(lane.times) if s <= t + 1e-6)
    while lane.index < idx:
        lane.pixels = next(lane.reader)
        lane.index += 1
    shot = Image.frombytes("RGB", (640, 480), lane.pixels)
    overlay = ImageDraw.Draw(shot)
    for event, col in [(a, AMBER), (b, MINT)]:
        if t + 1e-6 >= event["t"]:
            u, v = lane.uv([*event["xy"], 0.818])
            overlay.ellipse((u - 5, v - 5, u + 5, v + 5), outline=col, width=3)
    image.paste(shot, (24, 82))
    label(d, 698, 105, "夹爪沿球运动方向的位置   /   mm", WHITE, 24)
    x = lambda s: 749 + round(555 * (s - 13.5) / 3)
    y = lambda val: 411 - round(3.15 * val)
    for level in [0, 20, 40, 60, 80]:
        d.line((749, y(level), 1304, y(level)), fill="#3a5064")
        label(d, 698, y(level), str(level), SOFT, 18)
    for event, col in [(a, AMBER), (b, MINT)]:
        h = y(event["xy"][1] * 1000)
        d.line((x(event["t"]), h, x(a["hit"]), h), fill=col, width=3)
    for s in (13.5, 14.5, 15.5, 16.5):
        label(d, x(s) - 20, 435, str(s), SOFT, 17)
    pts = [(x(s), y(v)) for s, v in samples if s <= t + 1e-6]
    if len(pts) > 1:
        d.line(pts, fill=WHITE, width=4)
    d.line((x(t), 146, x(t), 415), fill=SOFT, width=1)
    label(d, 704, 485, f"旧目标 {old:.1f}", AMBER, 21)
    label(d, 916, 485, f"新目标 {new:.1f}", MINT, 21)
    label(d, 1130, 485, "白线  关节反馈", WHITE, 20)
    label(
        d, 704, 540, f"{b['t']:.2f} s 改轨    /    {accept:.2f} s 新段获接受", SOFT, 21
    )
    label(
        d,
        24,
        602,
        "仅给预测坐标加 32 mm 偏移，真实球未移动。此实验验证切换机制，成绩不计入正式对照。",
        AMBER,
        22,
    )
    writer.send(image.tobytes())
writer.close()
lane.reader.close()
subprocess.run(
    [
        ff.get_ffmpeg_exe(),
        "-v",
        "error",
        "-xerror",
        "-i",
        str(target),
        "-f",
        "null",
        "-",
    ],
    check=True,
)
print(proof)
