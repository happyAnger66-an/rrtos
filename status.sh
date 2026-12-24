#!/bin/bash
cd /home/ubuntu/zhangxiaoan/cua-speedrun
source env.sh
date
du -sh models data/Ubuntu.qcow2.zip cache .infer
for i in weights vm2 verifier2 infer-pypi prepare serve test_model smoke; do if test -f logs/$i; then echo "[$i]"; tail -n 2 logs/$i |cut -c1-160; fi; done
nvidia-smi --query-gpu=memory.free,utilization.gpu --format=csv
