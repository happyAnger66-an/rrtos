"""Verify the frozen P0-3.1 run, not acceptance thresholds for a future model."""

import csv, gzip, json
from pathlib import Path
from score import valid
from l3_replay import groups, digest, packet
from geometry import state
from PIL import Image, ImageDraw
from prepare import center, corners
import numpy as np


def read(f):
    return json.loads(Path(f).read_text())


def verify():
    assert (
        not valid([640, 0])
        and not valid([-1, 0])
        and not valid([15, 480])
        and valid([639, 479])
    )
    assert isinstance(json.loads(read("free.json")["text"]), dict)
    assert json.loads(read("forced.json")["text"]) == []
    mapping = read("mapping.json")
    slots = [l.split()[:2] for l in Path("order.txt").read_text().splitlines()]
    assert slots == [
        [k, g] for n, k in enumerate(sorted(mapping)) for g in groups[n:] + groups[:n]
    ]
    assert len(slots) == len(list(Path("blind/responses").glob("*.json.gz"))) == 99
    for k, g in slots:
        w = state(*mapping[k])
        with gzip.open(f"blind/responses/{k}_{g}.json.gz") as f:
            r = json.load(f)
        assert digest(json.dumps(packet(w, g)).encode()) == r["sha"]
        chunks = [
            json.loads(t[5:])
            for t in r["stream"]
            if t.startswith("data:") and t.strip() != "data: [DONE]"
        ]
        assert (
            "".join(
                c["delta"].get("content") or ""
                for chunk in chunks
                for c in chunk["choices"]
            )
            == r["text"]
        )
        assert r["finish"] in ("stop", "length") and r["http_ms"] >= r["ttft_ms"] > 0
        if g in ("C", "D"):
            z = json.loads(r["text"])
            assert 2 <= len(z) <= 12 and all(
                len(row) == 9 and all(type(x) in (int, float) for x in row) for row in z
            )
    for name, n in [("scores", 99), ("prediction", 18), ("vision", 9)]:
        assert len(list(csv.DictReader(open(name + ".csv")))) == n
    assert Path("report.html").read_text().count("<article ") == 9
    im = Image.new("RGB", (9 * 115, 70))
    for i in range(1, 4):
        for j in range(1, 4):
            frame = Image.open(state(i, j) / "input.png").crop((1280, 0, 1920, 480))
            a = ImageDraw.Draw(frame)
            a.polygon([tuple(x) for x in corners[i - 1]], outline="red")
            x, y = center(i)
            a.ellipse((x - 3, y - 3, x + 3, y + 3), fill="cyan")
            im.paste(
                frame.crop((int(x) - 57, 235, int(x) + 58, 305)),
                ((i * 3 + j - 4) * 115, 0),
            )
    im.save("rim.png")
    print(
        "PASS | 99 ordered slots, request hashes, raw SSE, 18 constrained arrays, 9 visual panels, bounds and probe"
    )
    rows = list(csv.DictReader(open("scores.csv")))
    for g in groups:
        rr = [x for x in rows if x["group"] == g]
        print(
            g,
            "latency/TTFT/tokens/cache",
            *[
                np.round(
                    np.percentile([float(x[key]) for x in rr], [50, 95]), 2
                ).tolist()
                for key in ["http_ms", "ttft_ms", "tokens", "cached"]
            ],
        )


if __name__ == "__main__":
    verify()
