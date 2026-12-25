#!/bin/bash
set -eu
cd "$(dirname "$0")"
docker build -t rrtos-ninfer:5090 - <Dockerfile
docker run --rm --gpus device=0 --user "$(id -u):$(id -g)" -v "$PWD:/work" rrtos-ninfer:5090 -ec 'cmake --preset rtx5090-release && cmake --build build/rtx5090-release --target ninfer-serve -j 12'
