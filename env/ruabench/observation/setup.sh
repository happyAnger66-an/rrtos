#!/usr/bin/env bash
# Run in the checkout on the host that can access GitHub. Do not replace the Isaac environment.
set -euo pipefail
host=${1:?SSH host}
dest=${2:-/home/ubuntu/zhangxiaoan/ruabench}
base=tests/ruabench/qwen4-35b-a3b-ninfer/cases/C-TR-02
pin=a0ce9cba25c2a09ab4f81b9285fe75f8c813f4a7
cache=$(mktemp -d)
git -C "$cache" init -q
git -C "$cache" fetch --depth=1 https://github.com/RLinf/RPent.git "$pin"
ssh "$host" "mkdir -p $dest/obs01/v2"
git -C "$cache" archive FETCH_HEAD rpent pyproject.toml | gzip | ssh "$host" "tar xzf - -C $dest/obs01/v2"
scp agent/ruabench/{grasp,sort_parcels}.py env/ruabench/run-sort.sh env/ruabench/observation/*.{py,sh} "$base/p0-1-observation/"*.{py,sh} "$host:$dest/obs01/"
