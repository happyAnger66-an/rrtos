"""Single-session L3 baseline. Read-only streams run throughout inference."""

import os
import json
import time
import threading
from pathlib import Path
from collections import deque
from PIL import Image
from observer import Streams, Recorder
from rpent.utils.rpc.http_rpc import HttpRpcClient
from rpent.utils.rpc.rpc_client import RpcError
from ruabench.runner.vla_adapter import VLAAdapter
from l3_motion import compile_plan, parse, check_send
from l3_qwen import request

OUT = Path(os.environ["OUT"])


class Frozen:
    def predict(self, obs):
        assert obs["control_hz"] == 20
        return self.batch


def make(*args, **kwargs):
    return VLAAdapter(Frozen())


def save(folder, obj):
    (folder / "decision.json").write_text(json.dumps(obj, indent=2))


def main():
    url = "http://127.0.0.1:" + os.environ["OBS_PORT"]
    writer = HttpRpcClient(url)
    readers = {k: HttpRpcClient(url) for k in ("observe", "motion_state")}
    for _ in range(120):
        os.kill(int(os.environ["SERVER_PID"]), 0)
        try:
            ep = writer.call("env.get_env_meta", timeout_s=300)["episode_id"]
            break
        except RpcError as e:
            if not any(
                x in str(e)
                for x in ("Connection refused", "reset by peer", "Remote end closed")
            ):
                raise
            time.sleep(0.5)
    else:
        raise TimeoutError("server unavailable")
    folder = OUT / "l3"
    folder.mkdir()
    first = writer.call("env.observe", timeout_s=90)
    initial = first["robots"]["panda"]
    (folder / "initial.json").write_text(json.dumps(initial, indent=2))
    history = deque(maxlen=20)
    lock = threading.Lock()
    driver = Frozen()
    policy = VLAAdapter(driver)

    def poll(k):
        r = readers[k].call("env." + k, timeout_s=30)
        if k == "observe" and r["episode_id"] == ep and r["status"]["active"]:
            t = r["captured_sim_time_s"]
            if not history or history[-1][0] < t:
                im = Image.fromarray(r["frames"]["external"][..., :3].copy())
                with lock:
                    history.append((t, im, r["cameras"]["external"]))
        return r

    def snapshot():
        r = writer.call("env.observe", timeout_s=20)
        if r["episode_id"] != ep:
            raise RuntimeError("episode changed")
        return r

    def send(obs, batch):
        driver.batch = batch
        data = policy(first)
        data.update(
            env_id=0,
            episode_id=ep,
            feedback_only=True,
            observed_sim_time_s=obs["sim_time_s"],
        )
        return writer.call("env.execute", kwargs=dict(payload=data), timeout_s=30)

    def execute(obs, points, t0, deadline, directory, rec):
        start = time.monotonic()
        ticks = round((obs["sim_time_s"] - t0) * 20) + 2
        rec.update(first_margin_ms=points[0][0] - 50 * ticks, offset=ticks)
        try:
            plan = compile_plan(points, obs["robots"]["panda"], ticks)
        except ValueError as e:
            rec.update(status=str(e), ik_ms=(time.monotonic() - start) * 1000)
            return
        rec.update(
            ik_ms=(time.monotonic() - start) * 1000,
            total=len(plan),
            sent_points=0,
            batches=[],
        )
        (directory / "commands.json").write_text(json.dumps(plan))
        due = t0 + ticks * 0.05
        obs = snapshot()
        while obs["status"]["active"] and obs["sim_time_s"] < due - 0.025:
            time.sleep(0.01)
            obs = snapshot()
        if obs["sim_time_s"] >= t0 + points[0][0] * 0.001 - 1e-6:
            rec["status"] = "expired"
            return
        for i in range(0, len(plan), 2):
            try:
                check_send(
                    obs["sim_time_s"],
                    due + i * 0.05,
                    deadline,
                    obs["status"]["active"],
                    obs["episode_id"],
                    ep,
                )
            except ValueError as e:
                rec["status"] = str(e)
                return
            before = obs["sim_time_s"]
            batch = plan[i : i + 2]
            obs = send(obs, batch)
            if obs["episode_id"] != ep:
                raise RuntimeError("stale ack")
            rec["batches"].append([before, obs["sim_time_s"], len(batch)])
            if (obs.get("action_result") or {}).get("success") is False:
                rec["status"] = "rejected"
                return
            rec["sent_points"] += len(batch)
        rec["status"] = "completed"

    def attempt(index, trigger, deadline):
        out = folder / f"window{index}"
        out.mkdir()
        obs = snapshot()
        rec = dict(
            window=index, trigger=trigger, state_s=obs["sim_time_s"], deadline=deadline
        )
        with lock:
            frames = list(history)
        if len(frames) < 3 or not obs["status"]["active"]:
            rec.update(status="no_snapshot")
            save(out, rec)
            return
        t0 = frames[-1][0]
        chosen = [
            min(frames, key=lambda f: abs(f[0] - t0 + dt)) for dt in (0.27, 0.13, 0)
        ]
        if len(set(f[0] for f in chosen)) != 3 or obs["sim_time_s"] - t0 > 0.201:
            rec.update(status="stale_snapshot")
            save(out, rec)
            return
        limit = round((deadline - t0) * 1000)
        rec.update(
            t0=t0,
            times=[f[0] for f in chosen],
            limit=limit,
            robot=obs["robots"]["panda"],
        )
        reply = request(chosen, rec["robot"], rec["state_s"], limit, out)
        current = snapshot()
        rec["after_s"] = current["sim_time_s"]
        try:
            pts = parse(reply["text"], reply["finish"], limit)
        except ValueError as exc:
            rec["status"] = str(exc)
        else:
            rec["points"] = pts
            execute(current, pts, t0, deadline, out, rec)
        save(out, rec)
        print(index, rec["status"], reply["http_ms"], reply["text"][:70], flush=True)

    with (OUT / "trace.jsonl").open("w") as f:
        log = Recorder(f)
        streams = Streams(ep, poll, log)
        streams.start()
        try:
            if os.getenv("CALIBRATE") == "1":
                from checks import calibrate

                calibrate(snapshot, execute, folder, initial)
            for i in range(5):
                trigger = 4 + 10 * i
                while not streams.terminal.wait(0.005):
                    if streams.errors:
                        raise RuntimeError(streams.errors)
                    if (
                        streams.latest.last.get("motion_state", {}).get("sim", -1)
                        >= trigger
                    ):
                        break
                if streams.terminal.is_set():
                    break
                attempt(i + 1, trigger, min(53, trigger + 10))
        finally:
            streams.close()
            log.close()
    assert not streams.errors and not log.dropped
    for _ in range(300):
        r = writer.call(
            "env.observe", kwargs=dict(final_evaluation=True, episode_id=ep)
        )
        if r.get("evaluation") is not None:
            writer.call("env.ack_final_evaluation", kwargs=dict(episode_id=ep))
            return
        time.sleep(0.25)
    raise TimeoutError("no evaluation")


if __name__ == "__main__":
    main()
