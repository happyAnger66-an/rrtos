#!/usr/bin/env bash
# Run serially on one GPU. Existing valid runs can be resumed without rewriting evidence.
set -euo pipefail
cd "${RUA_HOME:-/home/ubuntu/zhangxiaoan/ruabench}"
prefix=${1:-obs01}
for item in A1 B1 C1 B2 C2 A2 C3 A3 B3 A4 B4 C4 B5 C5 A5; do
  g=${item:0:1}
  seed=${item:1}
  d=runs/$prefix-$g-realtime-s$seed
  echo "$(date -Is) $item"
  if [[ ! -s $d/env_0/result.json ]]; then
    bash obs01/run.sh "$g" "$seed" "$prefix" >obs01/"$prefix$item".log 2>&1
  fi
  python3 - "$d" "$g" <<'PY'
import json,sys,pathlib
d=pathlib.Path(sys.argv[1])
a=json.load(open(d/'env_0/result.json'))
print(a["valid"],a["outcome"],a["task_result"]["score"],flush=True)
assert a["valid"] and a["mode"]=="realtime"
if sys.argv[2]!="A":
    last=json.loads((d/'streams.jsonl').read_text().splitlines()[-1])
    assert last==dict(channel='closed',errors=[],log_drops=0),last
PY
done
