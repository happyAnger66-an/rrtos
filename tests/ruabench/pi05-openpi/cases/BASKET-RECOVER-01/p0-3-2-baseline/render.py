"""Four official camera tracks aligned by simulation time. No frame interpolation."""

from bisect import bisect_right
from functools import lru_cache
import csv, sys, subprocess
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg as ff
from analyze import read, out, path, json

labels = {
    "O": "π0.5   离线",
    "R": "π0.5   实时",
    "A": "P0-2 A   一次预测",
    "C": "P0-2 C   连续修正",
}
colors = ["#80d3ff", "#ffbf78", "#c6bcff", "#67e1bf"]


@lru_cache(None)
def font(n):
    return ImageFont.truetype(
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", n, index=2
    )


def text(d, x, y, s, c="#edf6ff", n=20):
    d.text((x, y), s, font=font(n), anchor="lm", fill=c)


class Track:
    def __init__(self, k, i):
        self.k = k
        src = path(k + str(i))
        r = read(src / "result.json")
        v = src / "video"
        self.r = r
        self.end = r["sim_time_s"]
        self.times = [
            x["sim_time_s"] for x in map(json.loads, (v / "frames.jsonl").open())
        ]
        assert all(t <= u for t, u in zip(self.times, self.times[1:]))
        self.reader = ff.read_frames(
            str(v / "review.mp4"), input_params=["-threads", "1"]
        )
        assert next(self.reader)["size"] == (640, 480)
        self.pos = -1
        self.states = [
            (x["sim_time_s"], sum(x["joint_pos"][-2:]) * 1000)
            for x in map(json.loads, (src / "events.jsonl").open())
            if x["type"] == "state"
        ]
        self.timing = []
        if k in "OR":
            self.timing = list(
                csv.DictReader((out / f"seed{i}" / k / "timing.csv").open())
            )

    def paint(self, im, d, t, x, y, color):
        z = min(t, self.end)
        idx = max(0, bisect_right(self.times, z + 1e-6) - 1)
        while self.pos < idx:
            self.im = Image.frombytes("RGB", (640, 480), next(self.reader))
            self.pos += 1
        im.paste(self.im, (x, y + 42))
        d.rectangle((x, y, x + 639, y + 41), fill="#18304b")
        text(d, x + 10, y + 20, labels[self.k], color, 22)
        m = self.r["task_result"]["metrics"]
        text(
            d,
            x + 283,
            y + 20,
            f"终局   接 {m['caught_count']}/{m['released_count']}    入篮 {m['recovered_count']}    得分 {self.r['task_result']['score']}",
            n=18,
        )
        gap = min(self.states, key=lambda a: abs(a[0] - z))[1]
        hint = "夹爪 %.0f mm" % gap
        if t + 1e-5 >= self.end:
            hint += f"     ·     终局定格  {self.end:.2f} s"
        elif self.k in "OR":
            active = next(
                (
                    a
                    for a in reversed(self.timing)
                    if a["start"] and float(a["start"]) <= t + 1e-6
                ),
                None,
            )
            if (
                active
                and t < float(active["start"]) + int(active["applied"]) * 0.05 - 1e-6
            ):
                age = z - float(active["capture"])
                hint += f"    ·    观测 {float(active['capture']):.2f} s   已过 {age:.2f} s    ·    第 {int(active['request']) + 1} 块"
            else:
                hint += "    ·    等待动作"
        else:
            hint += "    ·    专用视觉与轨迹规划"
        text(d, x + 10, y + 541, hint, color, 18)

    def close(self):
        assert sum(1 for _ in self.reader) + self.pos + 1 == len(self.times)


def render(i):
    tracks = [Track(k, i) for k in "ORAC"]
    dest = out / f"seed{i}"
    duration = max(x.end for x in tracks)
    mp4 = dest / "compare.mp4"
    w = ff.write_frames(
        str(mp4),
        (1328, 1200),
        fps=20,
        codec="libx264",
        quality=None,
        macro_block_size=1,
        output_params=[
            "-threads",
            "3",
            "-preset",
            "veryfast",
            "-crf",
            "21",
            "-movflags",
            "+faststart",
        ],
    )
    w.send(None)
    for j in range(round(duration * 20) + 1):
        t = j / 20
        im = Image.new("RGB", (1328, 1200), "#0b192a")
        d = ImageDraw.Draw(im)
        text(d, 18, 29, f"连续接球   /   Seed {i}     ·     仿真时间同步  1×", n=25)
        text(
            d,
            680,
            29,
            "P0-2 为历史录像，场景外观不同    ·    右上为终局统计",
            "#9eb7cd",
            17,
        )
        text(d, 1178, 29, f"{t:05.2f} s", n=26)
        for k, track in enumerate(tracks):
            track.paint(im, d, t, 16 + 656 * (k % 2), 60 + 562 * (k // 2), colors[k])
        d.rectangle((16, 1188, 16 + int(1296 * t / duration), 1192), fill="#69e7c5")
        if j == {1: 107, 2: 304, 3: 481}[i]:
            im.save(dest / "preview.jpg", quality=90)
        w.send(im.tobytes())
    w.close()
    for v in tracks:
        v.close()
    subprocess.run(
        [
            ff.get_ffmpeg_exe(),
            "-v",
            "error",
            "-xerror",
            "-threads",
            "1",
            "-i",
            str(mp4),
            "-f",
            "null",
            "-",
        ],
        check=True,
    )
    print(i, duration, j + 1, mp4.stat().st_size)


if __name__ == "__main__":
    render(int(sys.argv[1]))
