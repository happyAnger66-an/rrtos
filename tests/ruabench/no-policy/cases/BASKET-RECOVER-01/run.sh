#!/usr/bin/env bash
set -euo pipefail
cd "${RUA_HOME:-/home/ubuntu/zhangxiaoan/ruabench}"
source env.sh
source src/.venv-isaac/bin/activate
export HOME=$PWD/home OBS_PORT=${OBS_PORT:-18794} CUDA_VISIBLE_DEVICES=0
export PYTHONPATH=$PWD/ball01:$PWD/obs01/v2:$PWD/src:$PWD/src/policy/agent/rpent
cd src
for item in "$@"; do
  [[ "$item" =~ ^[BC][123]$ ]]
  export GROUP=${item:0:1} OUT="$RUA_HOME/runs/${PREFIX:-ball01}-$item"
  test ! -e "$OUT"
  echo "$(date -Is) $item"
  python "$RUA_HOME/ball01/serve_joint.py" --policy-factory ball_probe:make \
    --task BASKET-RECOVER-01 --seed "${item:1}" --camera --depth --difficulty realtime \
    --evaluation-method-kind agent --evaluation-method observation-hold --output "$OUT" >"$OUT.log" 2>&1 &
  server=$!
  trap 'kill "$server" 2>/dev/null || true' EXIT
  SERVER_PID=$server python "$RUA_HOME/ball01/ball_probe.py"
  wait "$server"
  trap - EXIT
  python -c 'import os,json; r=json.load(open(os.environ["OUT"]+"/env_0/result.json")); print(r["outcome"], r["task_result"]["score"]);assert r["valid"]'
done
