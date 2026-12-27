# Source from the staging directory after setting LOG to an empty output directory.
set -euo pipefail
source ../env.sh
export CUDA_VISIBLE_DEVICES=0 PYTHONNOUSERSITE=1
restore=0
cleanup() {
    set +e
    if [[ -n ${monitor:-} ]]; then kill "$monitor"; fi
    if [[ -n ${server:-} ]]; then kill "$server"; wait "$server"; fi
    if ((restore)); then
        docker start rrtos-ninfer-qwen4
        for _ in {1..120}; do
            if curl -fs localhost:18784/v1/models > "$LOG/restored.json"; then echo restored;return 0;fi
            sleep 2
        done
        echo 'Check NInfer restoration' >&2
        exit 1
    fi
}
trap cleanup EXIT
trap 'exit 130' INT TERM
if docker ps --format '{{.Names}}' | grep -qx rrtos-ninfer-qwen4; then
    [[ ${HANDOVER:-0} == 1 ]]
    curl -fs localhost:18784/v1/models >"$LOG/before.json"
    restore=1
    docker stop rrtos-ninfer-qwen4
fi
nvidia-smi --query-gpu=timestamp,utilization.gpu,memory.used --format=csv -l 1 >"$LOG/gpu.csv" &
monitor=$!
