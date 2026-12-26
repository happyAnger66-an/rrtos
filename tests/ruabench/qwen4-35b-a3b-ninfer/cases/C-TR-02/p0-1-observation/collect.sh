#!/usr/bin/env bash
# After a completed matrix on the 5090.
set -euo pipefail
cd "${RUA_HOME:-/home/ubuntu/zhangxiaoan/ruabench}"
source env.sh
source src/.venv-isaac/bin/activate
export PYTHONPATH=$PWD/obs01/v2:$PWD/obs01:$PWD/src
export OUT=$PWD/obs01/validation
mkdir -p "$OUT" obs01/out
python obs01/checks.py runs/probe4-C-realtime-s1/initial.json > obs01/out/checks.txt
for seed in 1 2 3 4 5; do
  python obs01/video.py "$seed"
  python - "obs01/out/seed$seed/compare.mp4" <<'PY'
import subprocess,sys,imageio_ffmpeg as ff
subprocess.run([ff.get_ffmpeg_exe(),"-v","error","-xerror","-i",sys.argv[1],"-f","null","-"],check=True)
PY
  echo "seed $seed verified"
done
python obs01/summary.py obs01/out > obs01/out/summary.json
