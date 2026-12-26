"""Audit paired observation sources before making cross-method claims."""

from analyze import out, path, read, table
import yaml


def scenes():
    rows = []
    for i in (1, 2, 3):
        for g in "ABCOR":
            tag = g + str(i)
            src = path(tag)
            cfg = yaml.safe_load((src / "resolved.yaml").read_text())
            r = read(src / "result.json")
            scene = cfg["environment"]["scene"]
            a = r["scene_appearance"]
            assert (
                r["seed"] == cfg["run"]["seed"] == i
                and r["task_id"] == "BASKET-RECOVER-01"
            )
            if g == "R":
                assert read(path("O" + str(i)) / "result.json")["scene_appearance"] == a
            rows.append(
                dict(
                    tag=tag,
                    episode=r["episode_id"],
                    seed=i,
                    mode=r["mode"],
                    kind=scene["kind"],
                    workcell=scene["workcell_path"].split("/")[-1],
                    table=a["surfaces"]["table"]["name"],
                    instruction=r["instruction"],
                )
            )
    table(out / "scenes.csv", rows)


if __name__ == "__main__":
    scenes()
