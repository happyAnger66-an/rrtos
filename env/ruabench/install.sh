#!/bin/bash
# Ubuntu 22.04 x86_64. Requires uv, git, curl and g++.
set -euo pipefail
umask 077
if [[ "${ACCEPT_EULA:-}" != Y ]]; then
    echo "Review NVIDIA Isaac Sim terms before setting ACCEPT_EULA=Y" >&2
    exit 1
fi
cd "$(dirname "$0")"
mkdir -p logs tmp cache bin
source env.sh
uv python install 3.11 --no-bin
checkout() {
    local url=$1 ref=$2 path=$3 expected=$4
    if [[ ! -d "$path/.git" ]]; then
        git init -q "$path"
        git -C "$path" remote add origin "$url"
        git -C "$path" fetch --depth 1 origin "$ref"
        git -C "$path" checkout --detach FETCH_HEAD
    fi
    [[ "$(git -C "$path" rev-parse HEAD)" == "$expected" ]] || {
        echo "Unexpected revision in $path" >&2
        exit 1
    }
}
rua=e1cbd5195d1995bdc1510078a3df0c41d07a3f79
checkout https://github.com/RLinf/RUABench.git "$rua" src "$rua"
checkout https://github.com/isaac-sim/IsaacLab.git v2.3.2 IsaacLab 37ddf626871758333d6ed89cf64ad702aef127d0
uv venv --allow-existing .check --python 3.11
uv pip install --python .check/bin/python -e ./src pytest==8.4.2 numpy==1.26.0 scipy==1.15.3 'setuptools<81' 'usd-core>=25.5,<26'
bash src/scripts/install.sh isaac
