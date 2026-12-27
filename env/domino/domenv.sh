source ../env.sh
source dominoenv/bin/activate
export CUDA_HOME=$PWD/cuda TORCH_CUDA_ARCH_LIST=12.0 MAX_JOBS=4 SETUPTOOLS_SCM_PRETEND_VERSION=0.7.8
export PATH=$CUDA_HOME/bin:$PATH
export LD_LIBRARY_PATH=$CUDA_HOME/lib:${LD_LIBRARY_PATH:-}
