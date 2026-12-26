"""One RPent writer and two independent observation clients."""
import json
import os
import time
from rpent.utils.rpc.rpc_client import RpcError
from rpent.utils.rpc.http_rpc import HttpRpcClient
from observer import Recorder, Streams
from sort_parcels import SortAgent, D


def payload(policy, obs, seq):
    action = policy(dict(obs, request_id=seq))
    return dict(action, episode_id=obs["episode_id"], env_id=obs["env_id"],
                observed_sim_time_s=obs["captured_sim_time_s"])


def run():
    url = "http://127.0.0.1:" + os.environ["OBS_PORT"]
    writer = HttpRpcClient(url)
    readers = {k: HttpRpcClient(url) for k in ("observe","motion_state")}
    for _ in range(120):
        os.kill(int(os.environ["SERVER_PID"]), 0)
        try:
            meta = writer.call("env.get_env_meta", timeout_s=300)
            break
        except Exception as exc:
            if not any(msg in str(exc) for msg in ("Connection refused", "reset by peer", "Remote end closed")):
                raise
            time.sleep(.5)
    else:
        raise TimeoutError("RPent server unavailable")
    episode = meta["episode_id"]
    policy = SortAgent()
    obs = writer.call("env.observe", timeout_s=120)
    initial = obs
    with (D/"streams.jsonl").open("w") as out:
        log = Recorder(out)
        streams = Streams(episode, lambda k: readers[k].call("env."+k, timeout_s=30), log)
        seq = 0
        try:
            if os.environ["GROUP"] == "C":
                streams.start()
            while obs["status"]["active"] and not streams.terminal.is_set():
                assert obs["episode_id"] == episode
                data = payload(policy, obs, seq)
                if streams.errors:
                    raise RuntimeError(streams.errors)
                if streams.terminal.is_set():
                    break
                sent = time.monotonic()
                try:
                    obs = writer.call("env.execute", kwargs=dict(payload=data), timeout_s=120)
                except RpcError as exc:
                    # The episode can finish between an active reply and submission.
                    if not any(s in str(exc) for s in ("episode ended", "episode has ended", "episode is closed")):
                        raise
                    log.put(dict(channel="terminal_rejection", seq=seq, at=sent, reason=str(exc)))
                    break
                log.put(dict(channel="submit", seq=seq, at=sent, n=len(data["actions"])))
                log.put(dict(channel="ack", seq=seq, at=time.monotonic(), sim=obs["sim_time_s"]))
                seq += 1
        finally:
            streams.close()
            log.put(dict(channel="closed", errors=streams.errors, log_drops=log.dropped))
            log.close()
    if os.getenv("CAPTURE") == "1":
        from rpent.utils.rpc.http_rpc import _NumpyEncoder
        (D/"initial.json").write_text(json.dumps(initial, cls=_NumpyEncoder))
    for _ in range(240):
        result = writer.call("env.observe", kwargs=dict(final_evaluation=True, episode_id=episode))
        if result.get("evaluation") is not None:
            writer.call("env.ack_final_evaluation", kwargs=dict(episode_id=episode))
            break
        time.sleep(.25)
    else:
        raise TimeoutError("missing final evaluation")
    assert not streams.errors and not log.dropped


if __name__ == "__main__":
    run()
