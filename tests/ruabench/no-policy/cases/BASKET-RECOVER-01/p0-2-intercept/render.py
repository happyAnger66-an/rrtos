"""Synchronized 1x official cameras, annotated from recorded feedback only."""

import json
import subprocess
import sys
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path

import imageio_ffmpeg as ff
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from report import read
from scipy.spatial.transform import Rotation

BASE = Path("ball02/results")
WHITE, SOFT, MINT, AMBER = "#f3f7ff", "#bdccdc", "#68ebc9", "#ffbb74"
NAMES = ["A    一次预测", "B    打断重试", "C    连续修正"]
COLORS = ["#9bc6ff", "#f8bf81", MINT]
STAGES = dict(
    plan="接近拦截点",
    lost="失联暂停",
    resume="重新观测",
    revise="连续改轨",
    brake="减速重试",
    close="闭合夹爪",
    lift="提升",
    verify="复核",
    carry="搬运 · 释放",
)


@lru_cache(None)
def font(size):
    return ImageFont.truetype(
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", size, index=2
    )


def label(d, x, y, text, color=WHITE, size=22):
    d.text((x, y), text, fill=color, font=font(size), anchor="lm")


class Lane:
    def __init__(self, folder):
        r, b = read(folder)
        self.r, self.b = r, b
        self.end = r["sim_time_s"]
        raw = Path("runs") / b["source"] / "env_0/video"
        frames = list(map(json.loads, (raw / "frames.jsonl").read_text().splitlines()))
        self.times = [v["sim_time_s"] for v in frames]
        x, y, z, w, i, j, k = frames[1]["pose"]
        self.origin = np.array([x, y, z])
        self.rot = Rotation.from_quat([i, j, k, w]).as_matrix()
        self.reader = ff.read_frames(
            str(raw / "review.mp4"), input_params=["-threads", "1"]
        )
        assert next(self.reader)["size"] == (640, 480)
        self.index = -1
        self.events = [v for v in b["events"] if v["event"] != "track"]
        self.track = [v for v in b["events"] if v["event"] == "track"]
        self.metrics = r["task_result"]["metrics"]

    def uv(self, p):
        x, y, z = (np.array(p) - self.origin) @ self.rot
        return (round(320 - 625.22 * x / z), round(240 + 625.22 * y / z))

    def draw(self, image, x, t, n):
        ended = t + 1e-6 >= self.end
        t = min(t, self.end)
        idx = max(0, bisect_right(self.times, t + 1e-6) - 1)
        while self.index < idx:
            self.pixels = next(self.reader)
            self.index += 1
        shot = Image.frombytes("RGB", (640, 480), self.pixels)
        overlay = ImageDraw.Draw(shot)
        past = [e for e in self.events if e["t"] <= t + 1e-6]
        plans = [e for e in past if e["event"] == "plan"]
        changes = [e for e in past if e["event"] in ("revise", "brake")]
        seg = next((e for e in reversed(past) if e["event"] == "segment"), {})
        stage = next((e for e in reversed(past) if e["event"] in STAGES), None)
        recent = [e for e in self.track if t - 0.55 <= e["t"] <= t]
        if len(recent) > 1:
            pts = [
                self.uv([*e["p"], 0.818]) for e in recent if e["id"] == recent[-1]["id"]
            ]
            if len(pts) > 1:
                overlay.line(pts, fill="#083441", width=5)
                overlay.line(pts, fill=MINT, width=2)
        if plans and t < plans[-1]["hit"] + 0.18:
            u, v = self.uv([*plans[-1]["xy"], 0.818])
            for radius, color in [(10, "#452707"), (9, AMBER)]:
                overlay.ellipse(
                    (u - radius, v - radius, u + radius, v + radius),
                    outline=color,
                    width=2,
                )
        image.paste(shot.crop((0, 62, 640, 462)), (x, 134))
        d = ImageDraw.Draw(image)
        label(d, x + 14, 100, NAMES[n], COLORS[n], 27)
        score = max(
            (e["native_score"] for e in self.b["progress"] if e["sim_s"] <= t + 1e-6),
            default=0,
        )
        label(
            d,
            x + 427,
            100,
            f"当前得分   {self.r['final_score'] if ended else score} / 100",
            WHITE,
            21,
        )
        text = "待机 / 复位"
        if stage and (stage["event"] != "carry" or t - stage["t"] < 3.1):
            text = STAGES[stage["event"]]
        if seg.get("phase") == "ready" and (
            not stage or stage["event"] != "carry" or t - stage["t"] > 3.1
        ):
            text = "待机 / 复位"
        if ended:
            text = "成功 · 定格" if self.r["outcome"] == "success" else "失败 · 定格"
        label(d, x + 14, 569, text, WHITE, 23)
        label(
            d,
            x + 315,
            569,
            f"版本 {seg.get('version', 0)}     改轨触发 {len(changes)} 次",
            SOFT,
            20,
        )
        m = self.metrics
        label(
            d,
            x + 14,
            626,
            f"最终    抓到 {m['caught_count']}/{m['released_count']}      入篮 {m['recovered_count']}      {self.r['final_score']} 分",
            COLORS[n],
            24,
        )
        if changes and t - changes[-1]["t"] < 0.5:
            d.rectangle((x + 2, 135, x + 637, 532), outline=AMBER, width=5)


def render(seed):
    folder = BASE / f"seed{seed}"
    lanes = [Lane(folder / g) for g in "ABC"]
    target = folder / "compare.mp4"
    duration = max(l.end for l in lanes)
    writer = ff.write_frames(
        str(target),
        (1984, 768),
        fps=20,
        codec="libx264",
        quality=None,
        output_params=[
            "-threads",
            "3",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-movflags",
            "+faststart",
        ],
    )
    writer.send(None)
    for frame in range(round(duration * 20) + 1):
        t = frame / 20
        im = Image.new("RGB", (1984, 768), "#0f1c2b")
        d = ImageDraw.Draw(im)
        label(
            d,
            25,
            37,
            f"连续接球    /    Seed {seed}       轨迹预测与实时修正",
            WHITE,
            29,
        )
        label(
            d,
            1430,
            37,
            f"仿真  {t:05.2f} s    /    {duration:.2f} s       实时 1×",
            MINT,
            24,
        )
        for i, lane in enumerate(lanes):
            x = 16 + 656 * i
            d.rounded_rectangle((x, 68, x + 639, 662), radius=12, fill="#1b3045")
            lane.draw(im, x, t, i)
        axis = lambda sec: 30 + round(sec / duration * 1924)
        d.line((30, 692, 1954, 692), fill="#50657b", width=5)
        d.line((30, 692, axis(t), 692), fill=MINT, width=5)
        for k in range(5):
            launch = 3 + 10 * k
            if launch <= duration:
                pos = axis(launch)
                d.line((pos, 683, pos, 701), fill=WHITE, width=3)
                label(d, pos - 32, 730, f"第 {k + 1} 球", SOFT, 18)
        label(
            d, 745, 37, "绿线  观测轨迹      橙圈  预计截点      橙框  改轨", SOFT, 19
        )
        writer.send(im.tobytes())
        if frame == 104:
            im.resize((1240, 480)).save(folder / "preview.jpg", quality=92)
    writer.close()
    for lane in lanes:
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
    print(target, target.stat().st_size, flush=True)


if __name__ == "__main__":
    for seed in sys.argv[1:]:
        render(int(seed))
