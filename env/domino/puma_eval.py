"""P0-4. Register a policy callback inside the pinned DOMINO eval_policy loop."""
import dataclasses
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import eval_policy as native
import model2robotwin_interface as client
from clock_p04 import Clock


def plain(x):
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, np.generic):
        return x.item()
    return str(x)


def save(path, data):
    path.write_text(json.dumps(data, default=plain, ensure_ascii=False, indent=2))


def views(obs):
    return [obs["observation"][cam+"_camera"]["rgb"].copy() for cam in ("head", "left", "right")]


def reset_model(runner):
    runner.policy.reset("")
    assert not runner.policy.image_history and not runner.policy.history_frame_buffer
    assert runner.policy.raw_actions is None


def eval(task, runner, obs):
    runner.act(task, obs)


class Runner:
    def __init__(self, folder, mode, pool):
        self.folder = folder
        self.mode = mode
        self.pool = pool
        self.clock = None
        self.frames = []
        self.actions = []
        self.calls = []
        self.events = []
        self.policy = client.get_model(dict(policy_ckpt_path=os.environ["CKPT"], host="127.0.0.1",
                                           port=9001, unnorm_key="new_embodiment", history_k=4, history_stride=4))
        assert (self.policy.history_k, self.policy.history_stride, self.policy.action_chunk_size) == (4, 4, 16)
        predict = self.policy.client.predict_action

        def measure(req):
            begin = time.monotonic()
            response = predict(req)
            elapsed = (time.monotonic()-begin)*1000
            data = response["data"]
            actions = np.array(data["normalized_actions"])[0]
            assert actions.shape == (16, 14) and np.isfinite(actions).all()
            self.last = dict(model_ms=data["model_ms"], request_ms=elapsed, peak_mib=data["peak_mib"],
                             normalized=actions.copy(), history=len(req["examples"][0].get("history_images", [])))
            return response
        self.policy.client.predict_action = measure

    def start(self, task, obs):
        self.instruction = task.get_instruction()
        cfg = task.get_dynamic_motion_config()
        self.stop_on_contact = cfg.get("stop_on_contact", True)
        self.actor = cfg.get("check_z_actor", cfg["target_actor"])
        self.initial = self.actor.get_pose().p.copy()
        self.initial_basket = task.basket.get_pose().p.copy()
        self.threshold = cfg["check_z_threshold"]
        self.last = None
        self.policy.step(dict(lang=self.instruction, image=views(obs)), step=0)
        save(self.folder/"warmup.json", self.last)
        reset_model(self)
        self.clock = Clock(task.scene, self.mode == "realtime")
        self.task = task
        task.scene = self.clock

    def sample(self, phase):
        task = self.task
        self.events.append(dict(t=self.clock.sim, phase=phase, target=self.actor.get_pose().p.copy(),
                                basket=task.basket.get_pose().p.copy(),
                                stopped=bool(getattr(task, "_dynamic_object_stopped", False)),
                                first_grasp=getattr(task, "first_grasp_succeeded", None)))

    def advance(self):
        # Same callbacks as native take_action, with no new setpoint during inference.
        task = self.task
        task._update_kinematic_tasks()
        task.scene.step()
        if not task.transient_event:
            task._update_transient_checks()
        task._update_render()
        if task.check_success():
            task.eval_success = True
        if task.check_gripper_contact_dynamic_object() and self.stop_on_contact:
            task.stop_dynamic_object_motion()
        if not getattr(task, "_dynamic_object_stopped", False) and not task.check_dynamic_object_boundary():
            task.eval_fail = True
        if task.eval_success or task.eval_fail:
            task._record_metrics_step()
            return True
        return False

    def act(self, task, obs):
        if self.clock is None:
            self.start(task, obs)
        clock = self.clock
        index = task.take_action_cnt
        obs_t = clock.sim
        self.sample("observe")
        images = views(obs)
        self.frames.append((obs_t, images))
        example = dict(lang=self.instruction, image=images.copy())
        if index % 16 == 0:
            start, n = clock.wall, len(clock.times)
            future = self.pool.submit(self.policy.step, example, index)
            action = clock.wait(future, self.advance)
            finish = clock.wall
            stamps = clock.times[n:]
            self.calls.append(dict(index=index, sim=obs_t, wall=start, end=finish,
                                   wait_steps=len(stamps), age_ms=(clock.sim-obs_t)*1000,
                                   max_gap_ms=1000*max(np.diff([start]+stamps+[finish])),
                                   dropped=action is None))
            self.sample("return")
            if action is None:
                future.result()
                self.calls[-1].update(self.last)
                return
            self.calls[-1].update(self.last)
            self.calls[-1]["block"] = self.policy.raw_actions.copy()
        else:
            action = self.policy.step(example, index)
        original = self.policy.raw_actions[index % 16]
        np.testing.assert_array_equal(action, original[[0,1,2,3,4,5,12,6,7,8,9,10,11,13]])
        assert np.isfinite(action).all()
        self.actions.append(dict(index=index, t=clock.sim, q=action.copy()))
        task.take_action(action)
        self.sample("execute")
        self.end = clock.wall
        self.stop_t = clock.sim
        if task.eval_success or task.eval_fail or index+1 >= task.step_lim:
            self.frames.append((clock.sim, views(task.get_obs())))

    def finish(self, metrics, seed):
        clock = self.clock
        wall = self.calls[-1]["end"] if self.calls[-1]["dropped"] else self.end
        ratio = clock.sim / wall
        moving = max(np.linalg.norm(s["target"][:2]-self.initial[:2]) for s in self.events) > 1e-4
        max_gap = max([r["max_gap_ms"] for r in self.calls if r["end"]-r["wall"] >= .1] or [0])
        valid = moving and bool(self.calls)
        if clock.live:
            valid = valid and .95 <= ratio <= 1.05 and max_gap < 100 and any(r["wait_steps"] for r in self.calls)
        else:
            valid = valid and not any(r["wait_steps"] for r in self.calls)
        save(self.folder/"trace.json", dict(dt=clock.dt, steps=clock.times, observations=self.events,
                                            calls=self.calls, actions=self.actions))
        save(self.folder/"frames.json", [t for t,_ in self.frames])
        for i, (_, images) in enumerate(self.frames):
            np.save(self.folder/f"frame{i:04d}.npy", np.stack(images))
        result = dict(seed=seed, mode=self.mode, instruction=self.instruction, initial=self.initial,
                      basket=self.initial_basket, metrics=dataclasses.asdict(metrics),
                      contact=any(s["stopped"] for s in self.events),
                      lift=any(s["target"][2]-self.initial[2] > self.threshold for s in self.events),
                      basket_up=any(s["basket"][2]-self.initial_basket[2]>.02 for s in self.events),
                      moving=moving, sim=clock.sim, wall=wall, rtf=ratio, max_gap_ms=max_gap,
                      steps=len(clock.times), requests=len(self.calls), valid=bool(valid))
        save(self.folder/"result.json", result)
        print(json.dumps(result, default=plain), flush=True)


def main(task_name, manifest, layout, mode, output):
    frozen = native.EpisodeManifest.load(manifest)
    args = native.build_task_args(task_name, "demo_clean_dynamic", "puma100k")
    args.update(eval_video_log=False, render_freq=0, policy_name="p04_callback")
    frozen.validate_against(args)
    frozen.entries = [frozen.entries[int(layout)]]
    seed = frozen.entries[0]["seed"]
    task = native.class_decorator(task_name)
    sys.modules["p04_callback"] = sys.modules[__name__]
    with ThreadPoolExecutor(1) as pool:
        runner = Runner(Path(output), mode, pool)
        _, _, agg = native.eval_policy(task_name, task, args, runner, seed, test_num=1,
                                       instruction_type="unseen", manifest=frozen)
        runner.finish(agg.episodes[0], seed)


if __name__ == "__main__":
    main(*sys.argv[1:])
