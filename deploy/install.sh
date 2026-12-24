#!/bin/bash
set -eu
umask 077
source "$(dirname "$0")/env.sh"
mkdir -p "$BASE"/{logs,cache,tmp,models,data}
cd "$BASE"
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install uv==0.10.2
uv pip install --python .venv/bin/python -r "$ROOT/env/requirements.lock"
cua-speedrun install --skip-python-deps --skip-osworld-image
python "$ROOT/env/subset.py"
bash "$ROOT/inference/infer.sh"
