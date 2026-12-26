#!/usr/bin/env bash
# From the RUABench installation after runs have completed.
set -euo pipefail
base=${1:-sort-c}
trial=${2:-sort-fusion}
out=${3:-sort-fusion/evidence}
py=src/.venv-isaac/bin/python
for seed in 1 2 3 4 5; do
  d=runs/$trial-realtime-s$seed
  target=$out/seed$seed
  mkdir -p "$target"
  cp "$d/decisions.jsonl" "$d/env_0/result.json" "$d"/check*.png "$target/"
  "$py" "$(dirname "$0")/render.py" "runs/$base-realtime-s$seed" "$d" "$target/compare.mp4" --fusion
  "$py" - "$target/compare.mp4" <<'PY'
import subprocess, sys, imageio_ffmpeg as ff
subprocess.run([ff.get_ffmpeg_exe(), '-v', 'error', '-xerror', '-i', sys.argv[1], '-f', 'null', '-'], check=True)
PY
  echo "verified seed $seed"
done
