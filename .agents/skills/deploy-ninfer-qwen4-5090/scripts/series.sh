#!/bin/bash
# Usage: bash series.sh 1 2 3 4 5
set -euo pipefail
cd "$(dirname "$0")"
(( $# > 0 )) || { echo "Supply one or more distinct numeric seeds" >&2; exit 2; }
seen=' '
for seed in "$@";do
  [[ "$seed" =~ ^(0|[1-9][0-9]*)$ ]] || exit 2
  [[ "$seen" != *" $seed "* ]] || { echo "Duplicate seed $seed" >&2; exit 2; }
  seen+="$seed "
done
base=$PWD
logs=$(mktemp -d series-XXXXXX)
echo "$logs"
runs=()
for seed in "$@";do
  bash case.sh realtime "$seed" | tee "$logs/$seed.log"
  runs+=("$(head -1 "$logs/$seed.log")")
done
# Resolve ground truth only after the official runs have finished.
cd ../ruabench
source env.sh
source src/.venv-isaac/bin/activate
cd src
export PYTHONPATH=$PWD
python "$base/analyze.py" "${runs[@]}" | tee "$base/$logs/stats.txt"
python "$base/clip.py" "${runs[@]}"
