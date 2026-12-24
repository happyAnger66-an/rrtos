#!/bin/bash
set -eu
umask 077
source "$(dirname "$0")/../deploy/env.sh"
cd "$BASE"
cd data/runtime/cua-speedrun
bash scripts/prepare_osworld_qcow2.sh --output "$OSWORLD_QEMU_BASE_IMAGE" --download-dir "$OSWORLD_QCOW2_DOWNLOAD_DIR"
