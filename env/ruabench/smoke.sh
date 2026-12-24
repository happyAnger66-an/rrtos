#!/bin/bash
set -eu
cd "$(dirname "$0")"
source env.sh
source src/.venv-isaac/bin/activate
export HOME="$RUA_HOME/home" CUDA_VISIBLE_DEVICES=0
mkdir -p "$HOME" runs
python -m ruabench list >logs/list
python - <<'PY'
from importlib import import_module
from ruabench.core.native.build import STANDALONE_SPECS
for _, _, name, entry in STANDALONE_SPECS:
    if not callable(getattr(import_module('ruabench_native.' + name), entry)):
        raise RuntimeError(name)
    print(name, 'OK')
PY
if [[ ! -s "$RUABENCH_USD_ASSETS/ASSET_VERSION.json" ]]; then
    echo "Missing official assets at $RUABENCH_USD_ASSETS. Run ./assets.sh or set RUABENCH_USD_ASSETS." >&2
    exit 2
fi
cd src
python -m ruabench run --task C-TR-01 --check-config
python .github/scripts/gpu_smoke.py --sha e1cbd5195d1995bdc1510078a3df0c41d07a3f79 --output "$RUA_HOME/runs/smoke-$(date +%Y%m%d-%H%M%S)"
