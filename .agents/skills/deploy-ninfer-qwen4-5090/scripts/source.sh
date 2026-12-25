#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
rev=06013e643f84b02ed73b3b01a21ff26dfb3aa224
sum=c6b77a999850a83b34c2a070f9014944771108584633349d79a7dee28da1737b
if [[ ! -f src.tgz ]]; then
  curl -fSL --retry 3 "https://codeload.github.com/Neroued/ninfer/tar.gz/$rev" -o src.tgz.part
  mv src.tgz.part src.tgz
fi
echo "$sum  src.tgz" |sha256sum -c -
if [[ -d src ]];then
  test -f src/CMakeLists.txt
  echo "Existing src retained. Confirm it matches $rev before rebuilding."
else
  mkdir src
  tar xf src.tgz --strip-components=1 -C src
fi
