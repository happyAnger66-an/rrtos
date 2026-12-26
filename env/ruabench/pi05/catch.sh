#!/usr/bin/env bash
# Stage alongside bench.sh in $RUA_HOME/pi05. Opt-in GPU handover.
set -euo pipefail
cd "$(dirname "$0")"
source ../env.sh
cd "$RUA_HOME"
export HOME=$RUA_HOME/home CUDA_VISIBLE_DEVICES=0 PORT=18780
export PYTHONNOUSERSITE=1
prefix=${PREFIX:-catch32}
dir=$RUA_HOME/ball032/$prefix
mkdir "$dir"
python3 - <<'PY' | tee "$dir/weights.txt"
from pathlib import Path
import json,hashlib
files=[x for x in json.load(open('pi05/listing.json')) if x['type']=='file']
assert len(files)==29 and sum(x['size'] for x in files)==12295905850
for x in files:
    p=Path('pi05')/x['path']
    assert p.stat().st_size==x['size']
    if 'lfs' in x:
        h=hashlib.sha256()
        with p.open('rb') as f:
            for block in iter(lambda:f.read(8388608),b''):h.update(block)
        assert h.hexdigest()==x['lfs']['oid']
    else:
        h=hashlib.sha1(('blob %d\0'%x['size']).encode()+p.read_bytes())
        assert h.hexdigest()==x['oid']
    print(h.hexdigest(),x['path'])
PY
git -C src rev-parse HEAD > "$dir/versions.txt"
git -C pi05/RUABench-Policy-main/upstream_deps/openpi rev-parse HEAD >> "$dir/versions.txt"
sha256sum pi05/{bench,catch}.sh src/policy/vla/pi05/{server.py,panda_8dof.yaml} >> "$dir/versions.txt"
if curl -fs localhost:$PORT/metadata >/dev/null; then exit 2; fi
restore=0
cleanup(){
    set +e
    if [[ -n ${monitor:-} ]]; then kill "$monitor"; fi
    if [[ -n ${server:-} ]]; then kill "$server"; wait "$server"; fi
    if ((restore)); then
        docker start rrtos-ninfer-qwen4
        for _ in {1..120}; do
            if curl -fs localhost:18784/v1/models > "$dir/restored.json"; then echo restored;return 0;fi
            sleep 2
        done
        echo 'Check NInfer restoration' >&2
    fi
}
trap cleanup EXIT
if [[ ${HANDOVER:-0} == 1 ]] && docker ps --format '{{.Names}}'|grep -qx rrtos-ninfer-qwen4; then
    curl -fs localhost:18784/v1/models >"$dir/before.json"
    docker stop rrtos-ninfer-qwen4
    restore=1
fi
nvidia-smi --query-gpu=timestamp,utilization.gpu,memory.used --format=csv -l 1 >"$dir/gpu.csv" &
monitor=$!
bash pi05/bench.sh server >"$dir/openpi.log" 2>&1 &
server=$!
for _ in {1..160}; do
    if curl -fs localhost:$PORT/metadata > "$dir/metadata.json"; then break;fi
    kill -0 "$server" || exit 3
    sleep 3
done
python3 - "$dir/metadata.json" <<'PY'
import sys,json
m=json.load(open(sys.argv[1]))
assert m['backend']=='openpi' and m['protocol']=='ruabench.pi05.v1'
c=m['contract']
assert (c['control_hz'],c['execute_steps'],c['arms'][0]['wrist_view'])==(20,50,'wrist')
PY
source "$RUA_HOME/src/.venv-isaac/bin/activate"
cd src
for tag in "$@"; do
    [[ $tag =~ ^[OR][123]$ ]]
    mode=offline
    if [[ $tag == R* ]]; then mode=realtime; fi
    out=$RUA_HOME/runs/$prefix-$tag
    test ! -e "$out"
    date -Is; echo "$tag"
    python -m ruabench eval vla pi05 --task BASKET-RECOVER-01 --scene warehouse \
      --seed "${tag:1}" --difficulty "$mode" --endpoint "ws://127.0.0.1:$PORT" \
      --checkpoint ruabench-panda-pi05-h50 --output "$out" >"$out.log" 2>&1 || { tail -12 "$out.log";exit 4; }
    python - "$out/env_0/result.json" "$mode" "${tag:1}" <<'PY'
import sys,json
r=json.load(open(sys.argv[1]))
print(r['outcome'],r['task_result'],r['sim_time_s'],r['wall_time_s'])
assert r['valid'] and r['task_id']=='BASKET-RECOVER-01'
assert r['seed']==int(sys.argv[3]) and r['difficulty']['preset']==sys.argv[2]
PY
done
