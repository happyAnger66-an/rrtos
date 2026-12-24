#!/bin/bash
set -eu
umask 077
source "$(dirname "$0")/../deploy/env.sh"
cd "$BASE"
pid=$(cat logs/server.pid)
[[ "$pid" =~ ^[0-9]+$ ]] && [[ "$pid" -gt 1 ]] || exit 1
if grep -qF "$PWD/models/Qwen3-VL-8B-Instruct-FP8" "/proc/$pid/cmdline" && grep -qF '18091' "/proc/$pid/cmdline"; then
 kill -TERM "$pid"
else
 echo 'No matching server process'; exit 1
fi
