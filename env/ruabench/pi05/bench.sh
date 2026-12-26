#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
source ../env.sh
cd "$RUA_HOME/pi05"
export P5=$PWD
export ROOTPI=$P5/RUABench-Policy-main/upstream_deps/openpi
export OPENPI_DATA_HOME=$P5/RUABench-Policy-main/.cache/openpi
export CUDA_VISIBLE_DEVICES=0 XLA_PYTHON_CLIENT_PREALLOCATE=false JAX_PLATFORMS=cuda
export JAX_COMPILATION_CACHE_DIR=$P5/jax-cache HF_HUB_OFFLINE=1
export HOME=$RUA_HOME/home
export CK=$P5/ckpt/panda_gripper/pi05
export PYTHONNOUSERSITE=1
export PORT=${PORT:-18780}
case "${1:-help}" in
server)
 grep -q '^verified .*12295905850' dl.log
 if ! test -e "$CK/assets/rbench-pi05-mixed-v2-h50";then ln -s ruabench-panda-pi05-h50 "$CK/assets/rbench-pi05-mixed-v2-h50";fi
 cd "$RUA_HOME/src"
 exec "$ROOTPI/.venv/bin/python" -u -m policy.vla.pi05.server --contract policy/vla/pi05/panda_8dof.yaml --openpi-config pi05_rbench_panda --checkpoint "$CK" --port "$PORT" --host 127.0.0.1
 ;;
offline|realtime)
 curl -fsS "http://127.0.0.1:$PORT/metadata" |grep -q 'ruabench.pi05.v1'
 source "$RUA_HOME/src/.venv-isaac/bin/activate"
 export OUT=$RUA_HOME/runs/${BACKEND:-openpi}-$1-$(date +%Y%m%d-%H%M%S)
 echo "$OUT"
 cd "$RUA_HOME/src"
 python -m ruabench eval vla pi05 --task C-TR-01 --scene warehouse --seed 0 --difficulty "$1" --endpoint "ws://127.0.0.1:$PORT" --checkpoint "${WEIGHTS:-ruabench-panda-pi05-h50}" --output "$OUT" >"$OUT.log" 2>&1 || { tail -14 "$OUT.log";exit 1; }
 python - "$OUT/env_0/result.json" <<'PY'
import sys,json
r=json.load(open(sys.argv[1]))
print(r['instruction'],r['valid'],r['outcome'],r['task_result'],r['sim_time_s'],r['wall_time_s'])
assert r['valid'] and '5' in r['instruction']
PY
 ;;
*) echo "server | offline | realtime";exit 2;;
esac
