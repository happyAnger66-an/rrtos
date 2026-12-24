#!/bin/bash
set -eu
umask 077
source "$(dirname "$0")/../deploy/env.sh"
cd "$BASE"
export UV_HTTP_TIMEOUT=180 UV_CONCURRENT_DOWNLOADS=5
python3.10 -m venv .infer
uv pip install --python .infer/bin/python -r "$ROOT/inference/requirements.lock"
.infer/bin/python -c 'import torch,vllm;print(torch.__version__,vllm.__version__,torch.cuda.get_device_name())'
