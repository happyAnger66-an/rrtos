"""Read-only observation streams. Nothing here can send robot commands."""
import json
import queue
import threading
import time
import zlib


class Latest:
    def __init__(self, episode):
        self.episode = episode
        self.last = {}
        self.dropped = 0
        self.closed = False

    def accept(self, channel, item):
        if (self.closed or item["episode_id"] != self.episode or
                item["capture"] <= self.last.get(channel, {}).get("capture", -1)):
            self.dropped += 1
            return False
        self.last[channel] = item
        return True


class Recorder:
    def __init__(self, file, capacity=128):
        self.file = file
        self.q = queue.Queue(capacity)
        self.dropped = 0
        self.thread = threading.Thread(target=self.consume, daemon=True)
        self.thread.start()

    def put(self, row):
        try:
            self.q.put_nowait(row)
        except queue.Full:
            self.dropped += 1

    def consume(self):
        while (row := self.q.get()) is not None:
            print(json.dumps(row), file=self.file, flush=True)

    def close(self):
        self.q.put(None, timeout=2)
        self.thread.join(3)
        if self.thread.is_alive() or not self.q.empty():
            raise RuntimeError("recorder failed to drain")


class Streams:
    def __init__(self, episode, call, recorder):
        self.latest = Latest(episode)
        self.call = call
        self.recorder = recorder
        self.stop = threading.Event()
        self.terminal = threading.Event()
        self.errors = []
        self.threads = []

    def start(self):
        for channel, rate in (("observe", 15), ("motion_state", 20)):
            t = threading.Thread(target=self.read, args=(channel, rate), daemon=True)
            self.threads.append(t)
            t.start()

    def read(self, channel, rate):
        try:
            while not self.stop.is_set():
                start = time.monotonic()
                r = self.call(channel)
                end = time.monotonic()
                if not r["status"]["active"] and r["episode_id"] == self.latest.episode:
                    self.terminal.set()
                    return
                if self.stop.is_set():
                    return
                row = dict(channel=channel, episode_id=r["episode_id"], sent=start, received=end,
                           sim=r["sim_time_s"], capture=r.get("captured_sim_time_s", r["sim_time_s"]))
                if channel == "observe":
                    cam = r["cameras"]["wrist"]
                    rgb = r["frames"]["wrist"]
                    depth = r["depth_frames"]["wrist"]
                    assert rgb.shape[:2] == depth.shape and len(cam["pose"]) == 7
                    assert cam["sim_time_s"] == row["capture"]
                    row.update(frame=r["frame_id"], shape=depth.shape, pose=list(map(float, cam["pose"])),
                               rgb_crc=zlib.crc32(rgb.tobytes()), depth_crc=zlib.crc32(depth.tobytes()))
                else:
                    robot = r["robot_state"]
                    row.update(gap=float(robot["finger_gap"]), joints=list(map(float, robot["joint_pos"])))
                row["fresh"] = self.latest.accept(channel, row)
                self.recorder.put(row)
                self.stop.wait(max(0, start+1/rate-time.monotonic()))
        except Exception as e:
            if not self.stop.is_set():
                self.errors.append(repr(e))
            self.stop.set()

    def close(self):
        self.stop.set()
        for t in self.threads:
            t.join(5)
            if t.is_alive():
                self.errors.append("reader did not close")
        self.latest.closed = True
