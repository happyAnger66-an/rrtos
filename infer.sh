set -eu
source env.sh
export UV_HTTP_TIMEOUT=180 UV_CONCURRENT_DOWNLOADS=5
uv pip install --python .infer/bin/python -i https://pypi.org/simple 'vllm==0.11.2' 'transformers==4.57.3' 'numpy<2.3' 'setuptools<81'
.infer/bin/python -c 'import torch,vllm;print(torch.__version__,vllm.__version__,torch.cuda.get_device_name())'
