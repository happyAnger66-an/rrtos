#!/bin/bash
set -eu
umask 077
source "$(dirname "$0")/../deploy/env.sh"
cd "$BASE"
source .infer/bin/activate
export HF_HUB_OFFLINE=1
export CUDA_VISIBLE_DEVICES=0
export VLLM_WORKER_MULTIPROC_METHOD=spawn
exec vllm serve "$BASE/models/$VLLM_MODEL" --served-model-name "$VLLM_MODEL" --host 127.0.0.1 --port 18091 --max-model-len 12288 --max-num-seqs 1 --gpu-memory-utilization 0.56 --enforce-eager --limit-mm-per-prompt '{"image":5,"video":0}' --mm-processor-kwargs '{"max_pixels":1003520}' --disable-log-requests
