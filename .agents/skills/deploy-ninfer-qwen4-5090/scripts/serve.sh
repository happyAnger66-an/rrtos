#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
name=rrtos-ninfer-qwen4
case ${1:-start} in
stop) docker stop "$name"; docker rm "$name"; exit;;
logs) docker logs --tail 40 "$name"; exit;;
start) ;;
*) exit 2;;
esac
test -s qwen4_35b_a3b.ninfer
test -x src/build/rtx5090-release/apps/ninfer-serve
docker run -d --name "$name" --network host --gpus device=0 \
 --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD:/work:ro" \
 rrtos-ninfer:5090 -ec 'exec ./build/rtx5090-release/apps/ninfer-serve --config /work/qwen4.toml'
for i in {1..200}; do
 if ! docker inspect -f '{{.State.Running}}' "$name" 2>/dev/null |grep -q true; then docker logs --tail 18 "$name";exit 1;fi
 if curl -fs --max-time 3 http://127.0.0.1:18784/v1/models |grep -q qwen4-35b-a3b;then echo ready;exit 0;fi
 sleep 2
done
docker logs --tail 15 "$name"
exit 1
