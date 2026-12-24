#!/bin/bash
set -eu
cd "$(dirname "$0")"
source env.sh
bash src/scripts/download_assets.sh --dir "$RUABENCH_USD_ASSETS" "$@"
