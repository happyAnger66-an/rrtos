#!/usr/bin/env bash
set -euo pipefail
cd "${RUA_HOME:-/home/ubuntu/zhangxiaoan/ruabench}"
source env.sh
source src/.venv-isaac/bin/activate
export GROUP=${1:?group} OBS_PORT=${OBS_PORT:-18793} SORT_DIR=$PWD/obs01
seed=${2:?seed}
prefix=${3:-obs01}
export HOME=$PWD/home CUDA_VISIBLE_DEVICES=0 PYTHONPATH=$SORT_DIR/v2:$SORT_DIR:$PWD/src:$PWD/src/policy/agent/rpent
export OUT=$PWD/runs/$prefix-$GROUP-realtime-s$seed
test ! -e "$OUT"
curl -fsS http://127.0.0.1:18784/v1/models |grep -q qwen4-35b-a3b
if [[ $GROUP == A ]]; then
  SORT_MODES=realtime bash "$SORT_DIR/run-sort.sh" "$prefix-A" "$seed"
  exit
fi
[[ $GROUP == B || $GROUP == C ]]
cd src
python "$SORT_DIR/serve_joint.py" --policy-factory sort_parcels:make \
  --task C-TR-02 --scene warehouse --seed "$seed" --camera --depth --difficulty realtime \
  --evaluation-method-kind agent --evaluation-method qwen4-35b-a3b-ninfer --output "$OUT" >"$OUT.log" 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
SERVER_PID=$server python "$SORT_DIR/client.py"
wait "$server"
trap - EXIT
python -c 'import json,os; a=json.load(open(os.environ["OUT"]+"/env_0/result.json"));print(a["valid"],a["outcome"],a["task_result"]["score"]);assert a["valid"]'
