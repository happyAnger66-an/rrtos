"""Offline targets. Kept outside replay package."""

from pathlib import Path
import gzip, json
import numpy as np
from PIL import Image, ImageDraw
from l3_motion import parse, rot

root = Path("../ball03/results")


def read(p):
    return json.loads(p.read_text())


def state(i, j):
    return root / f"seed{i}/l3/window{j}"


def ctx(w):
    return json.loads((w / "prompt.txt").read_text().splitlines()[-1])


def events(i):
    with gzip.open(root / f"seed{i}/events.jsonl.gz") as f:
        return [r for r in map(json.loads, f) if r["type"] == "state"]


def ball(ev, j, t):
    e = min(ev, key=lambda s: abs(s["sim_time_s"] - t))
    p = np.array(e["entity_positions"][f"ball{j - 1}"])
    if abs(e["sim_time_s"] - t) <= 0.026 and 0.7 < p[2] < 1.2 and abs(p[0]) < 1:
        return p * 1000


class Cam:
    def __init__(self, c):
        a = c["camera"]
        self.f = a["intrinsic_matrix"][0][0]
        self.O = np.array(a["pose"][:3]) * 1000
        self.R = rot(a["pose"][3:])

    def pix(self, p):
        x, y, z = self.R.inv().apply(p - self.O)
        return np.array([320 - self.f * x / z, 240 + self.f * y / z]), 18 * self.f / -z

    def world(self, u, z=818):
        d = self.R.apply([(u[0] - 320) / self.f, (240 - u[1]) / self.f, -1])
        assert d[2] < 0
        return self.O + d * (z - self.O[2]) / d[2]


def audit():
    sheet = Image.new("RGB", (960, 9 * 118))
    baskets = Image.new("RGB", (640, 480))
    for i in [1, 2, 3]:
        e = events(i)
        for j in [1, 2, 3]:
            w = state(i, j)
            c = ctx(w)
            cam = Cam(c)
            m = read(w / "model.json")
            d = read(w / "decision.json")
            try:
                parse(m["text"], m["finish"], d["limit"])
            except ValueError as ex:
                assert str(ex) == d["status"]
            else:
                raise AssertionError()
            im = Image.open(w / "input.png")
            assert (
                im.size == (1920, 480)
                and c["times_s"] == d["times"]
                and len(set(d["times"])) == 3
            )
            if j == 1:
                baskets.paste(
                    im.crop((0, 200, 320, 440)), ((i - 1) % 2 * 320, (i - 1) // 2 * 240)
                )
            draw = ImageDraw.Draw(im)
            for k, t in enumerate(c["times_s"]):
                p = ball(e, j, t)
                u, r = cam.pix(p)
                assert np.linalg.norm(cam.world(u, p[2]) - p) < 1
                x, y = u + [k * 640, 0]
                draw.ellipse(
                    (x - r - 3, y - r - 3, x + r + 3, y + r + 3), outline="red", width=2
                )
            print(i, j, d["status"], u.round(2), p.round(1))
            sheet.paste(
                im.crop((0, 244, 1920, 480)).resize((960, 118)),
                (0, (3 * i + j - 4) * 118),
            )
    sheet.save("audit.png")
    baskets.save("basket.png")


if __name__ == "__main__":
    audit()
