# Source from Bash. Code and machine-local data can live in different trees.
export ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export BASE="${RRTOS_HOME:-$ROOT/.runtime}"
if [[ "$BASE" != /* ]]; then echo "RRTOS_HOME must be absolute" >&2; return 1; fi
export CUA_SPEEDRUN_HOME="$BASE/data"
export XDG_CACHE_HOME="$BASE/cache"
export HF_HOME="$BASE/cache/huggingface"
export TMPDIR="$BASE/tmp"
export OSWORLD_QCOW2_DOWNLOAD_DIR="$BASE/data"
export OSWORLD_QEMU_BASE_IMAGE="$BASE/data/cache/gym-anything/qemu/osworld_ubuntu.qcow2"
export VLLM_URL=http://127.0.0.1:18091
export VLLM_MODEL=Qwen3-VL-8B-Instruct-FP8
export LIBGUESTFS_BACKEND=direct
export VLLM_NO_USAGE_STATS=1 DO_NOT_TRACK=1 PYTHONDONTWRITEBYTECODE=1
if [[ -f "$BASE/.venv/bin/activate" ]]; then source "$BASE/.venv/bin/activate"; fi
