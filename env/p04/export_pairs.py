"""Run from p04. Original camera streams and per-request evidence stay on the host."""
from pathlib import Path
import sys
import json
from collections import defaultdict
from report import report
from compare import render


def main(dest, *runs):
    dest = Path(dest)
    dest.mkdir(exist_ok=True)
    result = report(runs)
    pairs = defaultdict(dict)
    for row in result["episodes"]:
        pairs[(row["task"],row["seed"])][row["mode"]] = row
    for (task,seed), pair in pairs.items():
        if len(pair) != 2:
            continue
        a,b = pair["offline"], pair["realtime"]
        video = dest/f"{task}-s{seed}.mp4"
        if not video.exists():
            tmp = video.with_suffix(".temp.mp4")
            render(a["source"],b["source"],task,str(tmp))
            tmp.replace(video)
        a["video"] = b["video"] = video.name
    (dest/"results.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))
    print(json.dumps(result["summary"]))


if __name__ == "__main__":
    main(*sys.argv[1:])
