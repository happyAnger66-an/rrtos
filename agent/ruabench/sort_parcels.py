"""C-TR-02 Panda baseline. Only public camera, proprioception and task geometry."""
import base64
import io
import json
import os
import time
import urllib.request

import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial.transform import Rotation
from ruabench.runner.vla_adapter import VLAAdapter
from grasp import D, ik, log

HZ = 20
SPEED = .022
URL = os.getenv("SORT_SERVER", "http://127.0.0.1:18784") + "/v1/chat/completions"


def candidates(r, *, components=None):
    meta = r["cameras"]["wrist"]
    x, y, z, w, i, j, k = meta["pose"]
    depth = r["depth_frames"]["wrist"]
    v, u = np.indices(depth.shape)
    K = np.array(meta["intrinsic_matrix"])
    rays = np.stack([(u+.5-K[0, 2])/K[0, 0], (K[1, 2]-v-.5)/K[1, 1], -np.ones_like(u)], -1)
    with np.errstate(invalid="ignore"):
        points = rays @ Rotation.from_quat([i, j, k, w]).as_matrix().T
        X, Y, Z = (points * depth[..., None] + [x, y, z]).transpose(2, 0, 1)
    # Top faces of items on the belt. Reject thin vertical carton walls.
    mask = (X > .103) & (X < .25) & (Z > .875) & (Z < .902) & (abs(Y) < .45)
    labels, _ = ndimage.label(mask)
    found = []
    for n, (a, b) in enumerate(ndimage.find_objects(labels), 1):
        sel = labels[a, b] == n
        if sel.sum() < 70:
            continue
        lo, hi = np.percentile(Y[a, b][sel], [1, 99])
        if .032 < hi-lo < .076:
            found.append((float((lo+hi)/2), (b.start-3, a.start-5, b.stop+3, a.stop+4)))
            if components is not None:
                components.append((labels == n, found[-1]))
    return sorted(found, reverse=True)


def identify(r, box, name):
    pic = Image.fromarray(r["frames"]["wrist"][..., :3]).crop(box)
    pic = pic.resize((pic.width*8, pic.height*8), Image.Resampling.LANCZOS)
    prompt = ("Classify the central item inside the open shipping carton. "
              "A round brown cylindrical mailing tube with a rounded end is TUBE. "
              "A pale rectangular package with flat faces is BOX. Reply only TUBE or BOX.")
    return query(pic, prompt, name, r, box=box), pic


def verify(r, crop, gap, reviewer=None):
    wrist = Image.fromarray(r["frames"]["wrist"][..., :3])
    wrist.thumbnail((416, 320))
    pair = Image.new("RGB", (256 + wrist.width, 320), "black")
    crop = crop.copy()
    crop.thumbnail((248, 320))
    pair.paste(crop, ((248-crop.width)//2, (320-crop.height)//2))
    pair.paste(wrist, (256, (320-wrist.height)//2))
    return (reviewer or query)(pair, inspection_prompt(gap), "check%06d" % round(r["sim_time_s"]*100), r, gap=gap)


def inspection_prompt(gap):
    return (
        "Robot grasp inspection. The gripper was commanded to close completely (0 mm). "
        f"Measured opening after lift: {gap*1000:.2f} mm (maximum opening 80 mm). "
        "If the fingers are separated by the thickness of an object, the object is held. "
        "Only report EMPTY if the fingers closed together with nothing between them. "
        "Image left: target before pickup. Right: look between the black fingers at bottom center "
        "after pickup. Classify the held object: curved surface and round cap = TUBE, "
        "flat cuboid with straight edges = BOX. Answer TUBE, BOX or EMPTY only.")



def query(pic, prompt, name, r, **details):
    buf = io.BytesIO()
    pic.save(buf, format="PNG")
    (D / (name+".png")).write_bytes(buf.getvalue())
    url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    content = [dict(type="image_url", image_url=dict(url=url)), dict(type="text", text=prompt)]
    payload = dict(model="qwen4-35b-a3b", temperature=0, max_tokens=12,
                   reasoning_effort="none", messages=[dict(role="user", content=content)])
    req = urllib.request.Request(URL, json.dumps(payload).encode(), {"Content-Type": "application/json"})
    start = time.monotonic()
    with urllib.request.urlopen(req, timeout=60) as f:
        reply = json.load(f)
    answer = reply["choices"][0]["message"]["content"].strip().upper()
    log(image=name, response=answer, elapsed=time.monotonic()-start, t=r["sim_time_s"], **details)
    return answer


class PathBuilder:
    def __init__(self, robot):
        self.q = np.asarray(robot["positions"])
        self.base = np.asarray(robot["base_pose"]["position_m"])
        self.rows = []

    def move(self, xyz, n, width=.08, linear=False):
        dest = self.q if xyz is None else ik(self.q, np.asarray(xyz)-self.base)
        for t in np.arange(1, n+1)/n:
            u = t if linear else t*t*(3-2*t)
            self.rows.append(np.r_[self.q+(dest-self.q)*u, width])
        self.q = dest

    def pick(self, y):
        self.move((.12, y+.035, 1.19), 32)
        for n, z, gap in [(12,1.112,.08),(10,1.02,.08),(10,.971,.08),
                          (6,.953,.08),(9,.953,0),(7,.981,0),(10,1.06,0),(15,1.164,0)]:
            lead = (len(self.rows)+n+3)/HZ
            self.move((.168, y+SPEED*lead, z), n, gap, True)
        self.move(None, 4, 0)

    def home(self, home):
        # Restore the calibrated wrist view before looking for another parcel.
        for u in np.linspace(0, 1, 39)[1:]:
            self.rows.append(np.r_[self.q+(home-self.q)*u*u*(3-2*u), .08])

    def place(self, side, offset):
        self.move((.005, side*.245, 1.198), 21, 0)
        self.move((-.18, side*.365, 1.17), 21, 0)
        self.move((-.295, side*.4+offset, 1.115), 16, 0)
        self.move((-.295, side*.4+offset, 1.023), 13, 0)
        self.move(None, 6, 0)
        self.move(None, 10)
        self.move((-.295, side*.4, 1.16), 15)



class SortAgent:
    def __init__(self):
        self.home = None
        self.pending = None
        self.releases = {"BOX": 0, "TUBE": 0}
        self.adapter = VLAAdapter(self)

    def __call__(self, r):
        self.rows = self.plan(r)
        return self.adapter(r)

    def predict(self, observation):
        return self.rows

    def plan(self, r, reviewer=None):
        robot = r["robots"]["panda"]
        now = r["sim_time_s"]
        gap = robot["state"]["finger_gap"]
        plan = PathBuilder(robot)
        if self.home is None:
            self.home = plan.q.copy()
        if self.pending:
            (initial, crop), self.pending = self.pending, None
            label = verify(r, crop, gap, reviewer)
            held = label in self.releases
            log(t=now, held=held, gap=gap, predicted=initial, verified=label)
            if held:
                plan.place(1 if label == "BOX" else -1, .047 if self.releases[label] % 2 else -.047)
                self.releases[label] += 1
            plan.home(self.home)
            return np.array(plan.rows)
        visible = candidates(r)
        log(t=now, visible=visible)
        for y, box in visible:
            if -.228 < y < .173:
                label, crop = identify(r, box, "t%06d" % round(now*100))
                if label in self.releases:
                    plan.pick(y)
                    self.pending = (label, crop)
                    log(pick=now, y=y, label=label)
                    return np.array(plan.rows)
        return np.tile(np.r_[plan.q, .08], (15, 1))


def make(*args, **kwargs):
    return SortAgent()
