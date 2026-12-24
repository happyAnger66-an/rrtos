#!/bin/bash
set -eu
cd /home/ubuntu/zhangxiaoan/cua-speedrun
source env.sh
if ss -ltn |grep -q ':18091 '; then echo 'Port 18091 already in use'; exit 1; fi
if test -s logs/server.pid && kill -0 "$(cat logs/server.pid)" 2>/dev/null; then echo 'Already started'; exit 1; fi
test -x .infer/bin/vllm
nohup ./serve.sh >logs/serve 2>&1 </dev/null &
echo $! >logs/server.pid
