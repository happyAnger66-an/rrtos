#!/usr/bin/env bash
# Stage alongside molmo_server.py, grasp.py, sort_parcels.py and molmo_*.py.
set -euo pipefail
cd "$(dirname "$0")"
LOG="$PWD/${1:?fresh batch name}"
mkdir "$LOG"
grep -q verified dl.log
source gpu.sh
export HOME="$RUA_HOME/home" PYTHONPATH="$PWD:$RUA_HOME/src"
git -C ../src rev-parse HEAD >"$LOG/revision"
sha256sum molmo*.py grasp.py sort_parcels.py molmo.sh >"$LOG/code.sha256"
pumaenv/bin/python -u molmo_server.py "${WARMUP:-../runs/sort-b-offline-s1/t000000.png}" >"$LOG/model.log" 2>&1 &
server=$!
for _ in {1..240};do
    if curl -fs localhost:18786/ | grep -q molmo2; then break; fi
    kill -0 "$server"
    sleep 1
done
curl -fs localhost:18786/
source ../src/.venv-isaac/bin/activate
export TASK MODE OUT
for TASK in ${TASKS:-C-TR-02 C-TR-01};do
    for seed in ${SEEDS:-1 2 3};do
        order="offline realtime"
        if ((seed % 2 == 0));then order="realtime offline";fi
        for MODE in ${MODES:-$order};do
            args=(--mode offline)
            if [[ "$MODE" = realtime ]];then args=(--difficulty realtime);fi
            for attempt in 1 2;do
                OUT="$LOG/$TASK-s$seed-$MODE-$attempt"
                date
                echo "$OUT"
                curl -fs localhost:18786/ >/dev/null
                if (cd ../src && python -m ruabench run --task "$TASK" --seed "$seed" \
                    --camera --depth "${args[@]}" --policy-factory molmo_agent:make \
                    --evaluation-method-kind agent --evaluation-method molmo2-8b-skill --output "$OUT") >"$OUT.log" 2>&1 &&
                    python -c 'import json,os; r=json.load(open(os.environ["OUT"]+"/env_0/result.json")); print(r["valid"],r["outcome"],r["task_result"]);assert r["valid"]';then
                    break
                fi
                tail -10 "$OUT.log"
                if [[ ! -e "$OUT/env_0/result.json" ]] && grep -q 'Traceback' "$OUT.log";then exit 1;fi
            done
        done
    done
done
