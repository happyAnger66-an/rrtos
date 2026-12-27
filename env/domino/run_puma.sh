#!/usr/bin/env bash
# Run from the p04 staging directory. Freeze once, then evaluate matching layouts.
set -euo pipefail
cd "$(dirname "$0")"
root=$PWD
LOG="$root/${1:?batch directory}"
mkdir "$LOG"
source gpu.sh
source domenv.sh
export PYTHONPATH=$root/fast:$root/setup:$root/curobo/src:$root/DOMINO:$root/DOMINO/script:$root/DOMINO/policy/PUMA:$root/DOMINO/policy/PUMA/examples/Robotwin/eval_files:$root/pumaenv/lib/python3.11/site-packages
export CKPT=$root/puma/checkpoints/steps_100000_pytorch_model.pt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=1
export HF_HUB_OFFLINE=1 P04_PREDICT_ONLY=1
python test_clock.py >"$LOG/synthetic.jsonl"
mkdir -p "$root/frozen"
sha256sum *.py *.sh > "$LOG/code.sha256"
cd DOMINO
for task in ${TASKS:-place_can_basket place_object_basket};do
    manifest="$root/frozen/$task.pkl"
    if [[ ! -s "$manifest" ]];then
        python -u script/screen_episodes.py --task_name "$task" --task_config demo_clean_dynamic \
            --seed 0 --test_num 3 --manifest_path "$manifest" >"$LOG/$task.screen.log" 2>&1
    fi
    sha256sum "$manifest" >> "$LOG/frozen.sha256"
done
if [[ ${FREEZE_ONLY:-0} = 1 ]];then exit 0;fi
[[ -s "$CKPT" ]]
cd policy/PUMA
PYTHONPATH=$PWD "$root/pumaenv/bin/python" -u "$root/puma_server.py" "$CKPT" >"$LOG/model.log" 2>&1 &
server=$!
cd "$root/DOMINO"
for _ in {1..300};do
    if grep -qx ready "$LOG/model.log"; then break; fi
    kill -0 "$server"
    sleep 1
done
grep -qx ready "$LOG/model.log"
for task in ${TASKS:-place_can_basket place_object_basket};do
    for layout in ${LAYOUTS:-0 1 2};do
        modes="offline realtime"
        if [[ "$layout" = 1 ]];then modes="realtime offline";fi
        for mode in ${MODES:-$modes};do
            for attempt in 1 2;do
                out="$LOG/$task-l$layout-$mode-$attempt"
                mkdir "$out"
                date
                echo "$out"
                python -u "$root/puma_eval.py" "$task" "$root/frozen/$task.pkl" "$layout" "$mode" "$out" \
                     >"$out.log" 2>&1 || { tail -12 "$out.log"; exit 1; }
                if python -c 'import json,sys;r=json.load(open(sys.argv[1]));print(r);assert r["valid"]' "$out/result.json";then break;fi
            done
        done
    done
done
