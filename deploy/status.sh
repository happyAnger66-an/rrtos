#!/bin/bash
set -eu
source "$(dirname "$0")/env.sh"
cd "$BASE"
cua-speedrun doctor --require local-vms --require osworld --require local-agent --require local-gpu
nvidia-smi --query-gpu=name,memory.free,utilization.gpu --format=csv
python "$ROOT/agent/init.py"
echo "Local model ready"
