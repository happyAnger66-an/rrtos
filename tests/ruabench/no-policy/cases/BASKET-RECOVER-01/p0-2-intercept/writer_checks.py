"""The real writer must fail closed on a timeout or a stale episode reply."""

import os
import tempfile
from unittest.mock import patch
import numpy as np
import client


def run(error):
    sent = []
    obs = dict(
        episode_id="new",
        status=dict(active=True),
        sim_time_s=0.0,
        captured_sim_time_s=0.0,
        frame_id=1,
        cameras=dict(external={}),
        frames=dict(external=np.zeros((4, 4, 3), dtype=np.uint8)),
    )

    class RPC:
        def __init__(self, url):
            pass

        def call(self, method, **kwargs):
            if method == "env.get_env_meta":
                return dict(episode_id="new")
            if method == "env.observe":
                return obs
            assert method == "env.execute"
            sent.append(method)
            if len(sent) > 1:
                raise RuntimeError("duplicate execute")
            if error == "timeout":
                raise TimeoutError("unknown action status")
            return dict(obs, episode_id="old")

    with (
        tempfile.TemporaryDirectory() as out,
        patch.dict(
            os.environ, dict(OUT=out, SERVER_PID=str(os.getpid()), OBS_PORT="1")
        ),
        patch.object(client, "HttpRpcClient", RPC),
        patch.object(client.Streams, "start", lambda self: None),
        patch.object(client, "VLAAdapter", lambda d: lambda obs: dict(actions=[{}])),
    ):
        try:
            client.main()
        except TimeoutError if error == "timeout" else AssertionError:
            assert len(sent) == 1
        else:
            raise RuntimeError("writer continued")
        print(error, "passed")


if __name__ == "__main__":
    run("timeout")
    run("wrong_episode")
