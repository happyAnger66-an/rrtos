#!/bin/bash
# Only for a 580.142 headless host lacking the Vulkan GLX/EGL userspace libraries.
set -eu
cd "$(dirname "$0")"
[[ "$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -1)" == 580.142 ]]
mkdir -p gfx/lib
cd gfx
if [[ ! -f driver.run ]]; then
    curl -fsSL --retry 4 -C - -o driver.run.part https://download.nvidia.com/XFree86/Linux-x86_64/580.142/NVIDIA-Linux-x86_64-580.142.run
    mv driver.run.part driver.run
fi
echo '20915fcf3ffe89c3550cf93b60a04a285453150d92e2468e1911a43620447563  driver.run' | sha256sum -c -
if [[ ! -d unpacked ]]; then sh driver.run --extract-only --target unpacked; fi
for f in unpacked/*so.580.142; do
    soname=$(readelf -d "$f" | sed -n 's/.*SONAME.*\[\(.*\)\].*/\1/p')
    if [[ -n "$soname" ]] && ! ldconfig -p | awk '{print $1}' | grep -Fxq "$soname"; then
        ln -sf "../$f" "lib/$soname"
    fi
done
cp unpacked/10_nvidia.json egl.json
