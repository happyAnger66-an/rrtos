# 自建视觉定位 · Qwen3-VL-8B-Instruct-FP8

复用 [5090 的本地 vLLM 服务配置](../../osworld-50/qwen3-vl-8b-instruct-fp8/README.md)。输入一张人工生成的 640×480 图片，不启动 OSWorld。单次[矩形定位](cases/blue-rectangle/README.md)通过。

在仓库根目录加载 `source deploy/env.sh`，确保模型服务可用，再执行 `QWEN_TEMPERATURE=0 python -m tests.test_model`。
