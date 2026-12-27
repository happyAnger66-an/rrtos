"""First stage of P0-3.3. Launch official 50-step offline rollouts."""

import datetime
import json
import os
from pathlib import Path
import subprocess
import sys

base = Path(__file__).resolve().parent
tasks = json.loads((base / "regression.json").read_text())
root = Path(sys.argv[1])
assert root.is_dir() and tasks["seeds"] == [1, 2, 3] and len(tasks["tasks"]) == 5
rows = []


def publish():
    tmp = root / "progress.tmp"
    tmp.write_text(json.dumps(rows, indent=2))
    tmp.replace(root / "progress.json")


for task in tasks["tasks"]:
    for seed in tasks["seeds"]:
        name = task["id"]
        row = dict(task=name, seed=seed, group=task["group"], status="running")
        rows.append(row)
        for attempt in (1, 2):
            folder = root / f"O50-{name}-{seed}-{attempt}"
            assert not folder.exists()
            cmd = [
                sys.executable,
                "-m",
                "ruabench",
                "eval",
                "vla",
                "pi05",
                "--task",
                name,
                "--seed",
                str(seed),
                "--difficulty",
                "offline",
                "--endpoint",
                "ws://127.0.0.1:" + os.environ["PORT"],
                "--checkpoint",
                "ruabench-panda-pi05-h50",
                "--output",
                str(folder),
            ]
            if task["scene"] != "default":
                cmd.extend(["--scene", task["scene"]])
            row.update(directory=folder.name, attempt=attempt)
            publish()
            print(datetime.datetime.now().isoformat(), folder.name, flush=True)
            with folder.with_suffix(".log").open("x") as log:
                rc = subprocess.run(
                    cmd, stdout=log, stderr=subprocess.STDOUT
                ).returncode
            src = folder / "env_0"
            result = src / "result.json"
            r = json.loads(result.read_text()) if result.exists() else {}
            if not r.get("valid"):
                if attempt == 2:
                    row.update(status="invalid", returncode=rc)
                    publish()
                    raise RuntimeError(f"Inspect {folder} after two invalid attempts")
                continue
            assert r["task_id"] == name and r["seed"] == seed and r["mode"] == "offline"
            row.update(
                status="valid",
                outcome=r["outcome"],
                score=r["task_result"]["score"],
                sim_s=r["sim_time_s"],
                wall_s=r["wall_time_s"],
            )
            publish()
            assert rc == 0
            models = json.loads(
                (src / "episodes" / r["episode_id"] / "model_requests.json").read_text()
            )["requests"]
            assert any((m.get("model_inference_s") or 0) > 0 for m in models)
            assert all(
                (src / "video" / f).stat().st_size > 0
                for f in ("review.mp4", "wrist.mp4")
            )
            print(row, flush=True)
            break
print("O50 completed", len(rows), flush=True)
