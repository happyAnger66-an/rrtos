#!/bin/bash
set -eu
cd /home/ubuntu/zhangxiaoan/cua-speedrun
source env.sh
cd data/runtime/cua-speedrun
bash scripts/prepare_osworld_qcow2.sh --output "$OSWORLD_QEMU_BASE_IMAGE" --download-dir "$OSWORLD_QCOW2_DOWNLOAD_DIR"
