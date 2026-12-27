"""No GPU or simulator is needed for this scheduler contract test."""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from clock_p04 import Clock


class Scene:
    def get_timestep(self):
        return .004

    def step(self):
        pass


def request(delay):
    time.sleep(delay)
    return 1


with ThreadPoolExecutor(1) as pool:
    pool.submit(request, 0).result()
    for live in (False, True):
        for delay in (0, .1, .3):
            clock = Clock(Scene(), live)
            assert clock.wait(pool.submit(request, delay), clock.step) == 1
            print(json.dumps(dict(live=live, delay=delay, wall=clock.wall, sim=clock.sim,
                                  steps=len(clock.times))))
            assert abs(clock.sim - (delay if live else 0)) <= .010
            assert not live or max([b-a for a,b in zip([0]+clock.times, clock.times)] or [0]) < .1
    clock = Clock(Scene(), True)
    assert clock.wait(pool.submit(request, .1), lambda: (clock.step(), True)[1]) is None
    assert len(clock.times) == 1
