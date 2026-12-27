"""Render one offline / real-time pair on the same simulator time axis."""
import bisect
import json
from pathlib import Path
import subprocess
import sys

import cv2
import imageio_ffmpeg
import numpy as np


def read(path):
    return json.loads(path.read_text())


def fit(im, w, h):
    y, x = im.shape[:2]
    r = min(w/x, h/y)
    a, b = round(r*x), round(r*y)
    out = np.zeros((h, w, 3), dtype=np.uint8)
    out[(h-b)//2:(h-b)//2+b,(w-a)//2:(w-a)//2+a] = cv2.resize(im, (a,b), interpolation=cv2.INTER_AREA)
    return out


def label(im, text, x, y, color=(223,232,244), size=.58):
    cv2.putText(im, text, (x,y), cv2.FONT_HERSHEY_SIMPLEX, size, color, 1, cv2.LINE_AA)


class Track:
    def __init__(self, directory):
        self.base = directory
        self.idx = -1
        self.molmo = (directory/"env_0").is_dir()
        if self.molmo:
            env = directory/"env_0"
            r = read(env/"result.json")
            self.times = [json.loads(line)["sim_time_s"] for line in
                          (env/"video/frames.jsonl").read_text().splitlines()]
            self.cap = cv2.VideoCapture(str(env/"video/review.mp4"))
            self.wcap = cv2.VideoCapture(str(env/"video/wrist.mp4"))
            self.wtimes = [json.loads(line)["sim_time_s"] for line in
                           (env/"video/wrist_frames.jsonl").read_text().splitlines()]
            self.widx = -1
            self.decisions = []
            for line in (directory/"decisions.jsonl").read_text().splitlines():
                d = json.loads(line)
                if "pick" in d:
                    self.decisions.append((d["pick"], "Pick plan: "+d["label"]))
                if "verified" in d:
                    self.decisions.append((d["t"], "After lift: "+d["verified"]))
            score = r.get("final_score")
            if score is None:
                score = sum(v for k,v in r["task_result"]["metrics"].items() if k.startswith("score_"))
            self.score = f'Final   {score} / 100    {r["outcome"]}'
            self.duration = r["sim_time_s"]
        else:
            r = read(directory/"result.json")
            self.times = read(directory/"frames.json")
            self.duration = r["sim"]
            self.score = 'Final   MS %.1f    %s' % (r["metrics"]["manipulation_score"],
                          "success" if r["metrics"]["success"] else r["metrics"].get("fail_reason") or "failed")
            self.decisions = [(row["sim"], "Block %02d    %.0f ms    +%d steps" %
                               (row["index"]//16+1,row["request_ms"],row["wait_steps"]))
                              for row in read(directory/"trace.json")["calls"]]
        assert r["valid"] and self.times
        self.seed = r["seed"]
        self.instruction = r["instruction"]

    def at(self, t):
        idx = max(0, bisect.bisect_right(self.times, t)-1)
        if self.molmo:
            while self.idx < idx:
                ok, self.im = self.cap.read()
                assert ok
                self.idx += 1
            widx = max(0, bisect.bisect_right(self.wtimes, t)-1)
            while self.widx < widx:
                ok, self.wr = self.wcap.read()
                assert ok
                self.widx += 1
            return [self.im, self.wr]
        if idx != self.idx:
            self.view = np.load(self.base/f"frame{idx:04d}.npy")[:,:,:,::-1]
            self.idx = idx
        return self.view

    def panel(self, t, side):
        out = np.full((620,640,3), (37,26,17), dtype=np.uint8)
        accent = (255,190,134) if side == 0 else (188,229,113)
        label(out, ["OFFLINE", "REAL TIME   1x"][side], 20, 30, accent, .67)
        label(out, self.score, 270, 30, accent)
        views = self.at(t)
        out[45:425] = fit(views[0],640,380)
        for i,v in enumerate(views[1:]):
            out[439:589,16+i*209:216+i*209] = fit(v,200,150)
        x = 235 if self.molmo else 444
        label(out,"Wrist" if self.molmo else "Left / right",x,478,accent,.52)
        label(out,"%.2f s" % min(t,self.duration),x,513,size=.65)
        if t>=self.duration:
            label(out,"END - held",x,546,size=.5)
        events = [(s,txt) for s,txt in self.decisions if s<=t]
        if events:
            s,txt=events[-1]
            label(out,"%.2fs   %s" % (s,txt),20,611,size=.5)
        return out


def render(left, right, name, output):
    cv2.setNumThreads(1)
    tracks = [Track(Path(left)), Track(Path(right))]
    a,b = tracks
    assert a.seed == b.seed and a.instruction == b.instruction and a.molmo == b.molmo
    speed = 4 if a.molmo or max(a.duration, b.duration) > 60 else 1
    fps = 20
    duration = max(a.duration, b.duration)
    header = np.full((56,1280,3), (51,36,25), np.uint8)
    label(header, f"{name}    /    Seed {a.seed}",20,36,size=.67)
    label(header, f"Simulation time   /   {speed}x replay", 895,36,size=.62)
    encoder = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-y",
                                "-f","rawvideo","-s","1280x676","-pix_fmt","bgr24","-r",str(fps),
                                "-i","-","-c:v","libx264","-threads","4","-pix_fmt","yuv420p","-crf","22",
                                "-preset","veryfast","-movflags","+faststart",output], stdin=subprocess.PIPE)
    try:
        for t in np.arange(0, duration+speed, speed/fps):
            row = np.hstack([track.panel(t,i) for i,track in enumerate(tracks)])
            row[:,639:641] = (67,57,47)
            encoder.stdin.write(np.vstack([header,row]).tobytes())
    finally:
        encoder.stdin.close()
        assert encoder.wait()==0


if __name__ == "__main__":
    render(*sys.argv[1:])
