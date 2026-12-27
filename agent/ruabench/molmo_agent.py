"""P0-4 Molmo2 pointing + prior Panda skills. No task-private state."""
import base64
import io
import json
import os
import re
import time
import urllib.request

import numpy as np
from PIL import Image, ImageDraw

import grasp
import sort_parcels as sort
from grasp import D, log
from molmo_point import intercept, point, select


def query(pic, prompt, name, r, **meta):
    buf = io.BytesIO()
    pic.save(buf, format="PNG")
    (D / (name+".png")).write_bytes(buf.getvalue())
    request = json.dumps(dict(png=base64.b64encode(buf.getvalue()).decode(), prompt=prompt)).encode()
    start = time.monotonic()
    with urllib.request.urlopen("http://127.0.0.1:18786/", request, timeout=30) as res:
        answer = json.load(res)
    log(obs=r["sim_time_s"], name=name, prompt=prompt, request_ms=(time.monotonic()-start)*1000,
        **answer, **meta)
    return answer["raw"].strip()


def enlarged(image):
    scale = min(8, 400 / max(image.size))
    return image.resize(tuple(max(1, round(dim*scale)) for dim in image.size), Image.Resampling.LANCZOS)


class Agent(sort.SortAgent):
    def __init__(self):
        super().__init__()
        self.number = os.environ["TASK"] == "C-TR-01"
        self.live = os.environ["MODE"] == "realtime"
        self.done = False
        self.seq = 0

    def __call__(self, r):
        if self.done:
            return {"finish": True}
        self.seq += 1
        self.started = time.monotonic()
        log(version=self.seq, obs=r["sim_time_s"], capture=r["captured_sim_time_s"], instruction=r["instruction"])
        action = super().__call__(r)
        log(version=self.seq, obs=r["sim_time_s"], rows=len(self.rows),
            submit_ms=1000*(time.monotonic()-self.started))
        return action

    def plan(self, r):
        now = r["sim_time_s"]
        robot = r["robots"]["panda"]
        if self.pending:
            return super().plan(r, reviewer=query)
        plan = sort.PathBuilder(robot)
        if self.home is None:
            self.home = plan.q.copy()
        camera = "external" if self.number else "wrist"
        im = Image.fromarray(r["frames"][camera][..., :3])
        limits = (-.265, .125) if self.number else (-.228, .173)
        masks = []
        fn = grasp.parcels if self.number else sort.candidates
        items = fn(r, components=masks)
        candidates = [(mask, item) for mask, item in masks if limits[0] < item[0] < limits[1]]
        log(t=now, version=self.seq, visible=items, captured=r["captured_sim_time_s"],
            request_id=r.get("request_id"))

        def wait(reason, steps=5):
            log(t=now, version=self.seq, wait=reason)
            return np.tile(np.r_[plan.q, .08], (steps, 1))

        if not candidates:
            return wait("no_candidate", 120 if self.number else 15)
        boxes = np.array([item[1] for _, item in candidates])
        roi = (max(0, int(boxes[:,0].min())-3), max(0, int(boxes[:,1].min())-3),
               min(im.width, int(boxes[:,2].max())+3), min(im.height, int(boxes[:,3].max())+3))
        if self.number:
            target = int(re.search("[1-6]", r["instruction"]).group())
            prompt = f"Point to the parcel with the number {target} on its white label."
        else:
            prompt = "Point to the center of the package inside the open carton."
        key = f"{self.seq:04d}"
        raw = query(enlarged(im.crop(roi)), prompt, key+"-point", r, roi=roi)
        pixel = point(raw, roi)
        selected = select(pixel, [m for m, _ in candidates], r["depth_frames"][camera])
        overlay = im.copy()
        for i, (mask, _) in enumerate(candidates):
            overlay.paste("cyan" if i == selected else "yellow", (0, 0, *im.size),
                          Image.fromarray(mask.astype("uint8")*75))
        draw = ImageDraw.Draw(overlay)
        if pixel is not None:
            x, y = pixel
            draw.ellipse((x-3,y-3,x+3,y+3), outline="red", width=2)
        if selected is not None:
            v, u = np.nonzero(candidates[selected][0])
            x, y = int(np.median(u)), int(np.median(v))
            draw.line((x-4,y,x+4,y), "lime", 2)
            draw.line((x,y-4,x,y+4), "lime", 2)
        overlay.save(D / (key+"-overlay.png"))
        log(t=now, version=self.seq, point=pixel, selected=selected)
        if selected is None:
            return wait("invalid_point")
        _, (y, box) = candidates[selected]
        crop = enlarged(im.crop(box))
        if self.number:
            raw = query(crop, grasp.OCR_PROMPT, key+"-digit", r, box=box)
            if grasp.ocr_decision(raw, target)["skill"] != "PICK":
                return wait("digit_mismatch")
            if y < -.155:
                return wait("too_early", max(1, int((-.15-y)*20/.022)))
        else:
            raw = query(crop, "Classify the central parcel. A brown cylindrical mailing tube "
                        "with rounded cap is TUBE. A flat rectangular package is BOX. "
                        "Reply only TUBE or BOX.", key+"-shape", r, box=box).upper()
            if raw not in self.releases:
                return wait("unknown_shape")
        elapsed = lambda: max(0, now - r["captured_sim_time_s"]) + (time.monotonic()-self.started if self.live else 0)
        age = elapsed()
        adjusted = intercept(y, age, limits)
        if adjusted is None:
            return wait("stale")
        if self.number:
            rows = grasp.trajectory(plan.q, plan.base, adjusted)
        else:
            plan.pick(adjusted)
            rows = np.array(plan.rows)
        if self.live and intercept(y, elapsed(), limits) is None:
            return wait("stale_at_submit")
        self.done = self.number
        if not self.number:
            self.pending = (raw, crop)
        log(pick=now, version=self.seq, y=y, command_y=adjusted, age=age, label=raw, box=box)
        return rows


def make(*args, **kwargs):
    return Agent()
