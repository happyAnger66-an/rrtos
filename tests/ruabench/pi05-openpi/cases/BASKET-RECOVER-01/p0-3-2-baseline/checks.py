"""Tests for the archival report. No simulator or policy invocations."""

from analyze import out, path, prior, calc_chunks, summarize, read, csv, shutil
from pathlib import Path
import subprocess
import imageio_ffmpeg as ff


def fixtures():
    cap = dict(
        type="inference_requested",
        request_id=1,
        captured_sim_time_s=1.0,
        sim_time_s=1.0,
        episode_id="e",
    )
    ev = dict(
        type="action_applied",
        chunk_id="interactive:1",
        index=2,
        execution_start_sim_s=1.2,
        action_end_sim_s=1.25,
        episode_id="e",
    )
    row = calc_chunks([cap], [ev, ev, dict(ev, episode_id="old")], {}, "e")[0]
    assert (row["applied"], row["age_ms"], row["client_ms"], row["first_index"]) == (
        1,
        200,
        None,
        2,
    )
    assert calc_chunks([cap], [], {}, "e")[0]["age_ms"] is None
    m = dict(
        caught_count=1,
        released_count=2,
        recovered_count=0,
        recovered_ids=[],
        **{f"subtask_R{k}": False for k in range(1, 5)},
    )
    r = dict(task_result=dict(metrics=m, score=0), outcome="failure")
    z = summarize([r])
    assert (z["common"], z["caught"], z["recovered"], z["success"]) == (2, 1, 0, 0)
    m["caught_count"] = 0
    assert summarize([r])["caught"] == 0
    for g, total in zip(
        "ABC", [(13, 11, 9, 6, 3), (12, 9, 6, 6, 1), (11, 10, 9, 7, 3)]
    ):
        h = prior(g)
        assert (
            tuple(
                h[k] for k in ("released", "caught", "recovered", "first3", "success")
            )
            == total
        )
    print("T00 T04 PASS")


def decode(p):
    subprocess.run(
        [
            ff.get_ffmpeg_exe(),
            "-v",
            "error",
            "-xerror",
            "-threads",
            "2",
            "-i",
            str(p),
            "-f",
            "null",
            "-",
        ],
        check=True,
    )


def check():
    episodes = set()
    for i in range(1, 4):
        for g in "OR":
            tag = g + str(i)
            src = path(tag)
            dest = out / f"seed{i}" / g
            r = read(dest / "result.json")
            assert r["valid"] and r["episode_id"] not in episodes
            episodes.add(r["episode_id"])
            rows = list(csv.DictReader((dest / "timing.csv").open()))
            assert rows and all(x["client_ms"] and x["model_ms"] for x in rows)
            assert all(int(x["applied"]) <= int(x["accepted"]) for x in rows)
            dt = [round(float(x["returned"]) - float(x["requested"]), 4) for x in rows]
            if g == "O":
                assert not any(dt)
            else:
                assert (
                    max(dt) > 0 and abs(r["wall_time_s"] / r["sim_time_s"] - 1) < 0.05
                )
            assert len({x["request"] for x in rows}) == len(rows)
            assert not any(float(x["gap_ms"]) < 0 for x in rows if x["gap_ms"])
            for name in ["review", "wrist"]:
                p = src / "video" / (name + ".mp4")
                decode(p)
                if name == "review":
                    shutil.copy(p, dest)
            print(
                tag,
                "valid",
                len(rows),
                "requests",
                sum(int(x["applied"]) for x in rows),
                "points",
                r["rejected_replies"],
                "rejected",
                r["out_of_limit_count"],
                "limits",
            )
        decode(out / f"seed{i}/compare.mp4")
        assert (
            read(path("O" + str(i)) / "result.json")["instruction"]
            == read(path("R" + str(i)) / "result.json")["instruction"]
        )
    print(
        "T01 T02 T03 T05 PASS: 6 episodes, 6 external + 6 wrist + 3 synchronized videos"
    )


if __name__ == "__main__":
    fixtures()
    if Path("results/seed3/compare.mp4").exists():
        check()
