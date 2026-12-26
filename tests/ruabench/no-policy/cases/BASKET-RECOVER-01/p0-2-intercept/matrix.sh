#!/usr/bin/env bash
set -euo pipefail
cd "${RUA_HOME:-/home/ubuntu/zhangxiaoan/ruabench}"
export TEST_SHIFT=0
prefix=${PREFIX:-paired}
sha256sum ball02/{catch,client,vision,observer,serve_joint,grasp}.py ball02/run.sh >"ball02/$prefix.sha"
port=18902
for item in A1 B1 C1 B2 C2 A2 C3 A3 B3; do
  sha256sum -c "ball02/$prefix.sha" --quiet
  for attempt in 1 2 3; do
    port=$((port+1))
    tag="$prefix$attempt"
    log="ball02/$tag-$item.log"
    test ! -e "$log"
    echo "$(date -Is) $tag-$item"
    if OBS_PORT=$port PREFIX=$tag bash ball02/run.sh "$item" >"$log" 2>&1; then
      tail -1 "$log"
      break
    fi
    if [[ -s "runs/$tag-$item/trace.jsonl" || $attempt == 3 ]]; then
      tail "$log"
      exit 1
    fi
    sleep 3
  done
done
