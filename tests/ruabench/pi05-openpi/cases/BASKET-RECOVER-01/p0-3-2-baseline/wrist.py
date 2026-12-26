"""Seed 1 ball 2: same simulated timestamps, wrist view and commanded/actual closure evidence."""

from render import path, Image, ImageDraw, text, json, ff, out
from bisect import bisect_right


def sheet():
    im = Image.new("RGB", (1336, 716), "#0b192a")
    d = ImageDraw.Draw(im)
    text(d, 18, 27, "Seed 1   /   第二球    ·    腕部相机同步回看", n=26)
    text(d, 901, 27, "时间为仿真时刻    ·    开度为实测值", "#9bc6ff", 18)
    for k, tag in enumerate(("O1", "R1")):
        p = path(tag)
        states = [
            (x["sim_time_s"], sum(x["joint_pos"][-2:]) * 1000)
            for x in map(json.loads, (p / "events.jsonl").open())
            if x["type"] == "state"
        ]
        frames = [
            x["sim_time_s"]
            for x in map(json.loads, (p / "video/wrist_frames.jsonl").open())
        ]
        stream = ff.read_frames(str(p / "video/wrist.mp4"))
        size = next(stream)["size"]
        pos = -1
        color = ["#80d3ff", "#ffbf78"][k]
        y = 60 + k * 324
        text(
            d,
            18,
            y + 13,
            (
                "π0.5 离线    ·    15.95 s 首次下达闭合目标",
                "π0.5 实时    ·    16.95 s 首次下达闭合目标",
            )[k],
            color,
        )
        for j, t in enumerate((15.95, 16.05, 16.30, 17.10)):
            idx = bisect_right(frames, t + 1e-6) - 1
            while pos < idx:
                data = next(stream)
                pos += 1
            x = 16 + j * 330
            im.paste(Image.frombytes("RGB", size, data).resize((316, 237)), (x, y + 36))
            gap = min(states, key=lambda a: abs(a[0] - t))[1]
            text(d, x, y + 295, f"{t:.2f} s      开度 {gap:.1f} mm", n=19)
        stream.close()
    im.save(out / "seed1/wrist.jpg", quality=93)


if __name__ == "__main__":
    sheet()
