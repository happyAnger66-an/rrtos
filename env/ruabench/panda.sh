#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
source env.sh
export HOME="$RUA_HOME/home" CUDA_VISIBLE_DEVICES=0
mkdir -p "$HOME" logs
source src/.venv-isaac/bin/activate
.check/bin/python panda_assets.py
python -u panda_test.py 2>&1 | tee logs/panda-test.log
grep -q '^PHYSICS_CAMERA_OK' logs/panda-test.log
