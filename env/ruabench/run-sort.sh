#!/usr/bin/env bash
set -euo pipefail
cd "${RUA_HOME:-/home/ubuntu/zhangxiaoan/ruabench}"
source env.sh
source src/.venv-isaac/bin/activate
export HOME="$RUA_HOME/home" CUDA_VISIBLE_DEVICES=0 PYTHONPATH="${SORT_DIR:-$RUA_HOME/sort}:$RUA_HOME/src"
prefix=${1:?run prefix}
shift
for seed in "$@"; do
  for mode in ${SORT_MODES:-offline realtime}; do
    [[ "$mode" == offline || "$mode" == realtime ]] || exit 2
    export OUT="$RUA_HOME/runs/$prefix-$mode-s$seed"
    [[ ! -e "$OUT" ]] || exit 2
    printf 'seed=%s mode=%s\n' "$seed" "$mode"
    args=(--mode offline)
    if [[ "$mode" = realtime ]]; then args=(--difficulty realtime); fi
    curl -fsS "${SORT_SERVER:-http://127.0.0.1:18784}/v1/models" | grep -q qwen4-35b-a3b
    echo "$OUT"
    (cd src && python -m ruabench run --task C-TR-02 --scene warehouse --seed "$seed" --camera --depth "${args[@]}" \
      --policy-factory sort_parcels:make --evaluation-method-kind agent --evaluation-method qwen4-35b-a3b-ninfer \
      --output "$OUT") >"$OUT.log" 2>&1 || { tail -15 "$OUT.log"; exit 1; }
    python -c 'import json,os; a=json.load(open(os.environ["OUT"]+"/env_0/result.json"));print(a["valid"],a["outcome"],a["task_result"]);assert a["valid"]'
  done
done
