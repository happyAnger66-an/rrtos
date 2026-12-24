export RUA_HOME="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PATH="$RUA_HOME/bin:$PATH"
export UV_PYTHON_INSTALL_DIR="$RUA_HOME/python" UV_CACHE_DIR="$RUA_HOME/cache/uv" UV_HTTP_TIMEOUT=200 UV_CONCURRENT_DOWNLOADS=6
export TMPDIR="$RUA_HOME/tmp" XDG_CACHE_HOME="$RUA_HOME/cache" HF_HOME="$RUA_HOME/cache/hf"
export RUABENCH_USD_ASSETS="${RUABENCH_USD_ASSETS:-$RUA_HOME/assets}" RUABENCH_ISAACLAB_PATH="$RUA_HOME/IsaacLab"
if [[ -e "$RUA_HOME/gfx/lib/libGLX_nvidia.so.0" ]]; then
export VK_ICD_FILENAMES=/etc/vulkan/icd.d/nvidia_icd.json
export LD_LIBRARY_PATH="$RUA_HOME/gfx/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export RUABENCH_COMPILER_TMP_ROOT="$RUA_HOME/tmp/rbc"
export __EGL_VENDOR_LIBRARY_FILENAMES="$RUA_HOME/gfx/egl.json"
fi
