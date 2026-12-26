"""RPent ball interception. No task state or model is used by this client."""

import os
import time
import zlib
from pathlib import Path

import numpy as np
from observer import Recorder, Streams
from rpent.utils.rpc.http_rpc import HttpRpcClient
from rpent.utils.rpc.rpc_client import RpcError
from ruabench.runner.vla_adapter import VLAAdapter


class Driver:
    def __init__(self):
        self.step = 0
        self.frames = []
        self.agent = None

    def observe(self, obs):
        if os.environ["GROUP"] == "D":
            self.frames.append(
                (obs["captured_sim_time_s"], obs["depth_frames"]["external"])
            )
        elif self.agent:
            self.agent.observe(obs)

    def predict(self, obs):
        robot = obs["robots"]["panda"]
        assert obs["control_hz"] == 20
        if self.step == 0:
            self.home = np.array(robot["positions"])
            print(robot, flush=True)
        if os.environ["GROUP"] == "D":
            n = (1, 2, 4)[min(self.step // 120, 2)]
            pts = np.tile(np.r_[self.home, 0.08], (n, 1))
            pts[:, 0] += (
                0.08 * np.sin(np.pi * (np.arange(1, n + 1) + self.step) / 60) ** 2
            )
            self.step += n
            return pts
        if self.agent is None:
            from catch import Agent

            self.agent = Agent(robot, os.environ["GROUP"], self.log)
        self.step += 1
        return self.agent.act(obs)


def make(*args, **kwargs):
    return VLAAdapter(Driver())


def main():
    url = "http://127.0.0.1:" + os.environ["OBS_PORT"]
    writer = HttpRpcClient(url)
    clients = {k: HttpRpcClient(url) for k in ("observe", "motion_state")}
    for _ in range(120):
        os.kill(int(os.environ["SERVER_PID"]), 0)
        try:
            episode = writer.call("env.get_env_meta", timeout_s=300)["episode_id"]
            break
        except RpcError as e:
            if not any(
                s in str(e)
                for s in ("Connection refused", "reset by peer", "Remote end closed")
            ):
                raise
            time.sleep(0.5)
    else:
        raise TimeoutError("RPent unavailable")
    driver = Driver()
    policy = VLAAdapter(driver)
    with (Path(os.environ["OUT"]) / "trace.jsonl").open("w") as f:
        log = Recorder(f)
        driver.log = log

        def note(obs, source):
            received = time.monotonic()
            assert obs["episode_id"] == episode
            if not obs["status"]["active"]:
                return
            key = next(k for k in obs["frames"] if "wrist" not in k)
            image = obs["frames"][key]
            log.put(
                dict(
                    channel="image",
                    source=source,
                    camera=key,
                    received=received,
                    sim=obs["sim_time_s"],
                    capture=obs["captured_sim_time_s"],
                    frame=obs["frame_id"],
                    crc=zlib.crc32(image.tobytes()),
                )
            )

        def poll(k):
            reply = clients[k].call("env." + k, timeout_s=30)
            if k == "observe":
                note(reply, "stream")
                if reply["episode_id"] == episode and reply["status"]["active"]:
                    driver.observe(reply)
            return reply

        streams = Streams(episode, poll, log)
        try:
            obs = writer.call("env.observe", timeout_s=90)
            note(obs, "boundary")
            print(obs["cameras"]["external"], flush=True)
            streams.start()
            while obs["status"]["active"] and not streams.terminal.is_set():
                data = policy(obs)
                log.put(
                    dict(
                        channel="send",
                        version=driver.agent.version if driver.agent else 0,
                        t=obs["sim_time_s"],
                        count=len(data["actions"]),
                        sent=time.monotonic(),
                    )
                )
                data.update(
                    env_id=0,
                    episode_id=episode,
                    observed_sim_time_s=obs["captured_sim_time_s"],
                )
                if streams.errors:
                    raise RuntimeError(streams.errors)
                if streams.terminal.is_set():
                    break
                try:
                    obs = writer.call(
                        "env.execute", kwargs=dict(payload=data), timeout_s=60
                    )
                except RpcError as e:
                    if not any(
                        k in str(e)
                        for k in (
                            "episode ended",
                            "episode has ended",
                            "episode is closed",
                        )
                    ):
                        raise
                    break
                note(obs, "boundary")
        finally:
            streams.close()
            log.put(dict(channel="closed", errors=streams.errors, drops=log.dropped))
            log.close()
    for _ in range(240):
        r = writer.call(
            "env.observe", kwargs=dict(final_evaluation=True, episode_id=episode)
        )
        if r.get("evaluation") is not None:
            writer.call("env.ack_final_evaluation", kwargs=dict(episode_id=episode))
            break
        time.sleep(0.25)
    else:
        raise TimeoutError("no final evaluation")
    if driver.frames:
        np.savez(
            Path(os.environ["OUT"]) / "depth.npz",
            t=[x[0] for x in driver.frames],
            depth=[x[1] for x in driver.frames],
        )
    assert not streams.errors and not log.dropped


if __name__ == "__main__":
    main()
