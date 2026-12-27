"""Read recorded evidence only. Aggregate by suite, task and mode, never across simulators."""
import json
from pathlib import Path
import sys
from collections import Counter, defaultdict
import numpy as np


def lines(path):
    with path.open() as stream:
        for line in stream:
            yield json.loads(line)


def molmo(p):
    env = p/"env_0"
    r = json.loads((env/"result.json").read_text())
    m = r["task_result"]["metrics"]
    score = sum(v for k,v in m.items() if k.startswith("score_"))
    if r.get("final_score") is not None:
        assert r["final_score"] == score, (p, score, r["final_score"])
    decisions = list(lines(p/"decisions.jsonl"))
    picks = [d for d in decisions if "pick" in d]
    responses = [d for d in decisions if "model_ms" in d]
    selected = [d for d in decisions if "point" in d]
    times = {str(round(d["pick"], 5)) for d in picks}
    requests = {}
    wall = []
    for d in lines(env/"policy-events.jsonl"):
        if d["type"] == "inference_requested":
            requests[str(d["request_id"])] = d
        elif d["type"] == "inference_returned":
            if str(round(requests[str(d["request_id"])]["sim_time_s"],5)) in times:
                wall.append(round(d["inference_s"]*1000, 2))
    age = []
    lag = []
    milestones = {}
    for d in lines(p/"events.jsonl"):
        if d["type"] == "state" and d.get("lag_s") is not None:
            lag.append(d["lag_s"]*1000)
        if d["type"] == "action_applied" and d["index"] == 0:
            obs = requests.get(d["chunk_id"].split(":")[-1])
            if obs and str(round(obs["sim_time_s"],5)) in times:
                age.append(round((d["sim_time_s"]-obs["captured_sim_time_s"])*1000, 2))
        if d["type"] == "subtask_completed":
            milestones[str(d.get("subtask"))] = d["sim_time_s"]
    return dict(task=r["task_id"], seed=r["seed"], mode=r["mode"], success=r["outcome"]=="success",
                score=score, outcome=r["outcome"], reason=r["task_result"].get("reason"), valid=r["valid"], instruction=r["instruction"],
                sim=r["sim_time_s"], wall=r["wall_time_s"], metrics={k:v for k,v in m.items()
                if k.startswith(("subtask_", "score_")) or k.endswith("_count")}, milestones=milestones,
                picks=picks, reviews=[d for d in decisions if "held" in d], points=len(selected),
                accepted=sum(d["selected"] is not None for d in selected),
                waits=Counter(d["wait"] for d in decisions if "wait" in d),
                rejected_replies=r.get("rejected_replies"), max_lag_ms=max(lag,default=None),
                max_mib=max((d["peak_mib"] for d in responses),default=None),
                model_ms=[round(d["model_ms"],2) for d in responses],
                request_ms=[round(d["request_ms"],2) for d in responses], age_ms=age, plan_ms=wall)


def puma(p):
    r = json.loads((p/"result.json").read_text())
    trace = json.loads((p/"trace.json").read_text())
    calls = trace["calls"]
    m = r["metrics"]
    return dict(r, task=p.name.split("-l")[0], score=m["manipulation_score"], success=m["success"],
                model_ms=[round(d["model_ms"],2) for d in calls],
                request_ms=[round(d["request_ms"],2) for d in calls],
                age_ms=[round(d["age_ms"],2) for d in calls if not d["dropped"]],
                plan_ms=[round(1000*(d["end"]-d["wall"]),2) for d in calls],
                max_mib=max(d["peak_mib"] for d in calls),
                wait_steps=sum(d["wait_steps"] for d in calls), dropped=sum(d["dropped"] for d in calls))


def stats(rows):
    def pct(k):
        values = [x for row in rows for x in row[k]]
        if not values:
            return None
        return [len(values), *np.percentile(values,[50,95]).round(2).tolist()]
    return dict(n=len(rows), success=sum(r["success"] for r in rows),
                score=round(np.mean([r["score"] for r in rows]),2),
                **{k:pct(k) for k in ["model_ms", "request_ms", "age_ms", "plan_ms"]})


def report(paths):
    pairs = defaultdict(dict)
    for directory in paths:
        for p in sorted(Path(directory).iterdir()):
            if not p.is_dir():
                continue
            if (p/"env_0/result.json").exists():
                if not json.loads((p/"env_0/result.json").read_text())["valid"]:
                    continue
                r = molmo(p)
            elif (p/"result.json").exists():
                r = puma(p)
            else:
                continue
            if r["valid"]:
                pair = pairs[(r["task"],r["seed"])]
                assert r["mode"] not in pair, p
                pair[r["mode"]] = dict(r, source=str(p))
    groups = defaultdict(list)
    for key, pair in pairs.items():
        if len(pair) == 2:
            a,b = pair["offline"], pair["realtime"]
            assert a["instruction"] == b["instruction"], key
            for k in ("initial","basket"):
                if k in a:
                    np.testing.assert_allclose(a[k],b[k],atol=1e-4)
        for mode, r in pair.items():
            groups[mode].append(r)
            groups[r["task"]+"/"+mode].append(r)
    assert not ({"C-TR-02", "C-TR-01"} & {k for k,_ in pairs} and
                any(k.startswith("place_") for k,_ in pairs))
    return dict(summary={k:stats(rows) for k,rows in groups.items()},
                episodes=[r for k in sorted(pairs) for r in pairs[k].values()])


if __name__ == "__main__":
    print(json.dumps(report(sys.argv[1:]), indent=2, ensure_ascii=False))
