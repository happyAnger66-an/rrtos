#!/usr/bin/env bash
set -euo pipefail
cd "${RUA_HOME:-/home/ubuntu/zhangxiaoan/ruabench}"
source env.sh
source src/.venv-isaac/bin/activate
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 HOME=$PWD/home OBS_PORT=${OBS_PORT:-18795} CUDA_VISIBLE_DEVICES=0
export PYTHONPATH=$PWD/ball02:$PWD/obs01/v2:$PWD/src:$PWD/src/policy/agent/rpent
cd src
for item in "$@"; do
  [[ "$item" =~ ^[ABCD][0123]$ ]]
  if [[ ${item:1} != 0 && ${TEST_SHIFT:-0} != 0 ]]; then exit 2; fi
  export GROUP=${item:0:1} OUT="$RUA_HOME/runs/${PREFIX:-ball02}-$item"
  test ! -e "$OUT"
  echo "$(date -Is) $item"
  python "$RUA_HOME/ball02/serve_joint.py" --policy-factory client:make \
    --task BASKET-RECOVER-01 --seed "${item:1}" --camera --depth --difficulty realtime \
    --evaluation-method-kind agent --evaluation-method intercept --output "$OUT" >"$OUT.log" 2>&1 &
  server=$!
  nvidia-smi --query-gpu=timestamp,utilization.gpu,memory.used --format=csv -l 1 >"$OUT.gpu" &
  monitor=$!
  trap 'kill "$monitor" "$server" 2>/dev/null || true' EXIT
  SERVER_PID=$server /usr/bin/time -o "$OUT.cpu" -f "%e %U %S %M" python "$RUA_HOME/ball02/client.py"
  wait "$server"
  kill "$monitor" || true
  trap - EXIT
  python -c 'import os,json; r=json.load(open(os.environ["OUT"]+"/env_0/result.json")); print(r["outcome"], r["task_result"]["score"]);assert r["valid"]'
done
