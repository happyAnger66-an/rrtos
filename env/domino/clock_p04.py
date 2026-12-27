"""Pace every native scene.step and advance physics *during* blocking requests."""
import time
from concurrent.futures import TimeoutError


class Clock:
    def __init__(self, scene, realtime):
        self.scene = scene
        self.dt = float(scene.get_timestep())
        self.live = realtime
        self.times = []
        self.start = time.monotonic()

    def __getattr__(self, name):
        return getattr(self.scene, name)

    @property
    def sim(self):
        return len(self.times) * self.dt

    @property
    def wall(self):
        return time.monotonic() - self.start

    def step(self):
        if self.live:
            pause = self.sim + self.dt - self.wall
            if pause > 0:
                time.sleep(pause)
        self.scene.step()
        self.times.append(self.wall)

    def wait(self, future, advance):
        if not self.live:
            return future.result()
        while not future.done():
            remaining = self.sim + self.dt - self.wall
            if remaining > 0:
                try:
                    return future.result(timeout=remaining)
                except TimeoutError:
                    if future.done():
                        break
            if not future.done() and advance():
                return None  # Terminal. No action is applied to a later episode.
        return future.result()
