set -eu
source env.sh
export PIP_CACHE_DIR="$BASE/data/cache/pip" PIP_DEFAULT_TIMEOUT=120
pip install 'https://download.pytorch.org/whl/cpu/torch-2.9.0%2Bcpu-cp310-cp310-manylinux_2_28_x86_64.whl' 'https://download.pytorch.org/whl/cpu/torchvision-0.24.0%2Bcpu-cp310-cp310-manylinux_2_28_x86_64.whl'
pip install 'cua-speedrun[osworld,gym,platform,modal]==0.3.14'
