"""TC01 and TC06. Run with deployed policy and RPent on PYTHONPATH."""
import io
import json
import sys
import os
import tempfile
import client
import threading
import time
from pathlib import Path
from unittest.mock import patch

import numpy as np
from rpent.utils.rpc.http_rpc import _from_json
from client import payload
from sort_parcels import SortAgent
from observer import Latest, Recorder, Streams


def equivalence(path):
    obs = json.loads(path.read_text(), object_hook=_from_json)
    with patch("sort_parcels.query", return_value="TUBE"):
        original = SortAgent()(dict(obs, request_id=0))["actions"]
        adapted = payload(SortAgent(), obs, 0)["actions"]
    assert len(original) == len(adapted) == 115
    for x,y in zip(original, adapted):
        assert x["joint_names"] == y["joint_names"] and x["kind"] == y["kind"] == "joint_abs"
        assert x["duration_s"] == y["duration_s"] == .05
        for key in ("values","gripper_width_m"):
            np.testing.assert_allclose(x[key],y[key],atol=1e-6,rtol=0)
    assert set(x["gripper_width_m"] for x in original)=={0,.08}
    print("TC01 passed: 115 identical joint rows, width in meters, 50 ms")


def backlog():
    started = threading.Event()
    class Slow(io.StringIO):
        def write(self, value):
            if not started.is_set():
                started.set()
                time.sleep(.5)
            return super().write(value)
    recorder = Recorder(Slow(), 4)
    recorder.put(0)
    assert started.wait(1)
    begin = time.monotonic()
    for i in range(30):
        recorder.put(i)
    elapsed = time.monotonic()-begin
    assert recorder.dropped == 26 and elapsed < .1
    recorder.close()
    cache = Latest("one")
    def push(t, episode="one"):
        return cache.accept("observe", dict(episode_id=episode, capture=t))
    assert push(2) and not push(2) and not push(1) and not push(3,"old")
    assert cache.last["observe"]["capture"] == 2
    cache.closed = True
    assert not push(4)
    calls = []
    def terminal(name):
        calls.append(name)
        return dict(status=dict(active=False),episode_id="one")
    streams = Streams("one", terminal, None)
    streams.start()
    streams.close()
    assert not streams.errors and sorted(calls)==["motion_state","observe"]
    print("TC06 passed: 500 ms stall, 26 drops, enqueue ms", round(elapsed*1000,3))


def terminal_race():
    methods = []
    class RPC:
        def call(self, name, **kwargs):
            methods.append(name)
            if name=="env.execute":
                raise client.RpcError(name, "episode ended")
            return dict(episode_id="one", status=dict(active=True), evaluation={})
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, dict(
        GROUP="B", OBS_PORT="18793", SERVER_PID=str(os.getpid()), CAPTURE="0")
    ), patch.object(client,"D",Path(tmp)), patch.object(client,"HttpRpcClient",return_value=RPC()), \
            patch.object(client, "payload",return_value={"actions":[{}]}):
        client.run()
        events = list(map(json.loads,(Path(tmp)/"streams.jsonl").read_text().splitlines()))
        assert [e["channel"] for e in events]==["terminal_rejection","closed"]
    assert methods==["env.get_env_meta","env.observe","env.execute","env.observe","env.ack_final_evaluation"]
    print("TC06 terminal race passed: no retry and archived verdict acknowledged")


if __name__ == "__main__":
    terminal_race()
    backlog()
    equivalence(Path(sys.argv[1]))
