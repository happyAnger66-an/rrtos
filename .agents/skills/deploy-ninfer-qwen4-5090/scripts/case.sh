#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
seed=${2:-0}
[[ "$seed" =~ ^[0-9]+$ ]] || exit 2
mode=${1:-offline}
case "$mode" in
offline) args=(--mode offline);;
realtime) args=(--difficulty realtime);;
*) exit 2;;
esac
cd ../ruabench
source env.sh
source src/.venv-isaac/bin/activate
export HOME="$RUA_HOME/home" CUDA_VISIBLE_DEVICES=0
export OUT="$RUA_HOME/runs/ninfer-$mode-s$seed-$(date +%Y%m%d-%H%M%S)"
curl -fsS http://127.0.0.1:18784/v1/models |grep -q qwen4-35b-a3b
mkdir -p "$OUT.agent"
echo "$OUT"
sed -e 's/Qwen3-VL-8B-Instruct-FP8/qwen4-35b-a3b/g' -e 's/127.0.0.1:18091/127.0.0.1:18784/g' \
 -e "s/model=MODEL,temperature/model=MODEL,reasoning_effort='none',temperature/" qagent/grasp.py >"$OUT.agent/grasp.py"
grep -q 'reasoning_effort' "$OUT.agent/grasp.py"
grep -q '18784' "$OUT.agent/grasp.py"
export PYTHONPATH="$OUT.agent:$RUA_HOME/src"
cd src
python -m ruabench run --task C-TR-01 --scene warehouse --seed "$seed" --camera --depth "${args[@]}" \
 --policy-factory grasp:make --evaluation-method-kind agent \
 --evaluation-method qwen4-35b-a3b-ninfer --output "$OUT" >"$OUT.log" 2>&1 || { tail -15 "$OUT.log";exit 1; }
python - <<'PY'
import json,os,statistics
from pathlib import Path
d=Path(os.environ['OUT'])
r=json.loads((d/'env_0/result.json').read_text())
times=[j['elapsed'] for j in map(json.loads,(d/'decisions.jsonl').read_text().splitlines()) if 'response' in j]
print(r['seed'],r['instruction'],r['valid'],r['outcome'],r['task_result'],len(times),statistics.median(times)*1000 if times else None)
assert r['valid']
PY
