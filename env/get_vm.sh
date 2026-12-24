#!/bin/bash
set -eu
source "$(dirname "$0")/../deploy/env.sh"
cd "$BASE/data"
archive=Ubuntu.qcow2.zip
checksum=b795b6cd4c69b252c1b4f10150a347795555032501b60fd031751ed09b896712
if [[ ! -f "$archive" ]]; then
  curl -fsSL --retry 5 -C - -o "$archive.part" "https://modelscope.cn/datasets/xlangai/ubuntu_osworld/resolve/master/$archive"
  echo "$checksum  $archive.part" | sha256sum -c -
  mv "$archive.part" "$archive"
else
  echo "$checksum  $archive" | sha256sum -c -
fi
