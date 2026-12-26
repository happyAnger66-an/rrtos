#!/usr/bin/env bash
set -euo pipefail
cd "${RUA_HOME:-/home/ubuntu/zhangxiaoan/ruabench}"
export CALIBRATE=0 PREFIX=${PREFIX:-l3v3}
sha256sum ball03/{l3_motion,l3_client,l3_qwen,observer,serve_joint}.py ball03/run.sh >ball03/frozen.sha
for i in 1 2 3; do
  sha256sum -c --quiet ball03/frozen.sha
  OBS_PORT=$((19000+i)) bash ball03/run.sh A$i >ball03/formal$i.log 2>&1
  tail -5 ball03/formal$i.log
done
