#!/bin/bash
set -eu
cd /home/ubuntu/zhangxiaoan/cua-speedrun
source env.sh
case "${1:-smoke}" in
 smoke) export QWEN_MAX_STEPS=12 ;;
 osworld-50) export QWEN_MAX_STEPS=100 ;;
 *) echo 'run.sh [smoke|osworld-50]'; exit 2 ;;
esac
export QWEN_TEMPERATURE=0
python agent/init.py
cua-speedrun doctor --require local-vms --require osworld --require local-agent >logs/doctor || { cat logs/doctor; exit 1; }
exec cua-speedrun benchmark --dataset "./${1:-smoke}" --agent ./agent --no-gpu --compute local --environment local --host local --runner local --parallel-evaluations 1 --no-input --env QWEN_MAX_STEPS --env QWEN_TEMPERATURE
