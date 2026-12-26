"""Offline annotated review. Camera projection is never available to the live policy through this script."""

from functools import lru_cache
import subprocess
import sys
import imageio_ffmpeg as ff
from PIL import Image, ImageDraw, ImageFont
import numpy as np
import json
from analyze import read, root, out, prefix, load_states, diagnostic
from l3_motion import rot, pose


@lru_cache(None)
def font(size):
    return ImageFont.truetype(
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", size, index=2
    )


def render(i):
    run = root / f"{prefix}-A{i}"
    dest = out / f"seed{i}"
    r = read(dest / "result.json")
    states = load_states(run)
    base = read(dest / "l3/initial.json")["base_pose"]
    frames = list(map(json.loads, (dest / "frames.jsonl").open()))
    camera = frames[1]["pose"]

    def uv(p):
        x, y, z = rot(camera[3:]).inv().apply(np.asarray(p) - camera[:3])
        return int(320 - 625.22 * x / z), int(240 + 625.22 * y / z)

    windows = []
    for w in sorted((dest / "l3").glob("window*")):
        d = read(w / "decision.json")
        m = read(w / "model.json")
        windows.append(
            (d, m, diagnostic(m, d), Image.open(w / "input.png").resize((552, 138)))
        )
    reader = ff.read_frames(str(run / "env_0/video/review.mp4"))
    size = next(reader)["size"]
    assert size == (640, 480)
    path = dest / "review.mp4"
    writer = ff.write_frames(
        str(path),
        (1280, 680),
        fps=20,
        codec="libx264",
        quality=None,
        output_params=[
            "-threads",
            "3",
            "-crf",
            "20",
            "-preset",
            "veryfast",
            "-movflags",
            "+faststart",
        ],
    )
    writer.send(None)
    mint = "#61ebce"
    gold = "#ffbe61"
    light = "#aac4de"
    trail = []
    for idx, data in enumerate(reader):
        c = Image.new("RGB", (1280, 680), "#0b1829")
        a = ImageDraw.Draw(c)
        t = frames[idx]["sim_time_s"]
        s = min(states, key=lambda x: abs(x["sim_time_s"] - t))
        c.paste(Image.frombytes("RGB", size, data), (24, 88))

        def label(x, y, text, color="white", n=22):
            a.text((x, y), text, font=font(n), fill=color)

        label(24, 20, f"连续接球    /    Seed {i}     ·     Qwen4  ×  NInfer", n=29)
        label(700, 26, "L3   世界坐标轨迹     /     实时  1×", mint)
        label(1120, 24, f"{t:05.2f} s", n=26)

        def dot(xy, col):
            x, y = xy
            a.ellipse(
                (24 + x - 5, 88 + y - 5, 24 + x + 5, 88 + y + 5),
                fill=col,
                outline="black",
            )

        def line(pts, col):
            if len(pts) > 1:
                a.line([(24 + x, 88 + y) for x, y in pts], fill=col, width=3)

        trail.append(uv(pose(s["joint_pos"][:7], base)[0]))
        line(trail, mint)
        dot(trail[-1], mint)
        label(24, 589, "●  实测手部中心（FK）", mint, 19)
        label(265, 589, "●  完整提案投影（仅供诊断）", gold, 19)
        label(
            24,
            627,
            f"夹爪间距   {sum(s['joint_pos'][7:]) * 1000:.1f} mm     ·     最终得分   {r['final_score']}     ·     最终接球   {r['task_result']['metrics']['caught_count']} / {len(windows)}",
            light,
            19,
        )
        a.rounded_rectangle((686, 88, 1254, 656), 18, fill="#152a42")
        active = [w for w in windows if w[0]["t0"] <= t]
        if not active:
            label(715, 124, "等待首个观测窗口", mint, 26)
            label(715, 190, "每球只请求一次，仿真持续推进。", light)
            label(715, 235, "整条轨迹通过校验后才下发。", light)
        else:
            d, m, pts, im = active[-1]
            label(
                705,
                103,
                f"第 {d['window']} 球    /    模型输入   "
                + "   ".join(f"{x:.2f}s" for x in d["times"]),
                light,
                20,
            )
            c.paste(im, (694, 150))
            if t < d["after_s"]:
                label(707, 314, "正在生成完整轨迹…", mint, 26)
            else:
                st = d["status"]
                why = {
                    "time": "路点时间非法",
                    "count": "外层格式或点数不符",
                    "shape": "路点格式不符",
                    "incomplete:length": "达到 512 token 上限",
                    "json": "JSON 解析失败",
                    "ik": "逆运动学无解",
                    "table": "桌面净空不足",
                    "velocity": "速度超限",
                    "acceleration": "加速度超限",
                    "expired": "首点过期",
                }.get(st, st)
                label(
                    707,
                    306,
                    why + ("   ·   未下发" if not d.get("sent_points") else ""),
                    gold,
                    25,
                )
                label(
                    707,
                    359,
                    f"首 token  {m['ttft_ms']:.0f} ms     完整请求  {m['http_ms']:.0f} ms",
                    n=21,
                )
                label(
                    707,
                    403,
                    f"生成 {m['usage']['completion_tokens']} tokens    /    下发 {d.get('sent_points', 0)} 个控制点",
                    light,
                    20,
                )
                label(707, 451, "原始输出节选", mint, 18)
                raw = " ".join(m["text"].split())
                for j in range(2):
                    label(707, 488 + 32 * j, raw[40 * j : 40 * j + 40], n=17)
                if pts:
                    path2 = [uv(np.array(p[1:4]) / 1000) for p in pts]
                    line(path2, gold)
                    for q in path2:
                        dot(q, gold)
                    dot(trail[-1], mint)
                    close = next((p for p in pts if p[-1] == 0), None)
                    if close:
                        label(
                            707,
                            584,
                            f"计划闭合 {d['t0'] + close[0] / 1000:.2f} s    /    实际未闭合",
                            gold,
                            20,
                        )
                else:
                    label(707, 584, "无可完整解析的轨迹，未绘制提案。", light, 19)
        if abs(t - 5.7) < 0.01:
            c.save(dest / "preview.jpg", quality=92)
        writer.send(c.tobytes())
    writer.close()
    assert idx + 1 == len(frames)
    subprocess.run(
        [
            ff.get_ffmpeg_exe(),
            "-v",
            "error",
            "-xerror",
            "-i",
            str(path),
            "-f",
            "null",
            "-",
        ],
        check=True,
    )
    print(i, idx + 1, "decoded")


if __name__ == "__main__":
    render(int(sys.argv[1]))
