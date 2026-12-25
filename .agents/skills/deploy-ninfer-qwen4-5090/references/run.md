# 5090 部署与排障

- 部署目录为 `/home/ubuntu/zhangxiaoan/ninfer`。宿主 Ubuntu 22.04、32 逻辑 CPU、125 GiB 内存，RTX 5090 32 GB，驱动 580.142。镜像基于已有 Blackwell CUDA 13.0.88、Ubuntu 24.04，仅在派生镜像内安装依赖。不要覆盖原来的 APEX 镜像。
- [NInfer 代码版本](https://github.com/Neroued/ninfer/tree/06013e643f84b02ed73b3b01a21ff26dfb3aa224) 通过 codeload 下载。source.sh 固定 tar 包 SHA-256。若上游重新打包导致不匹配，先核对来源和解压内容。切换提交时使用干净的构建目录。
- [量化模型版本](https://huggingface.co/neroued/Qwen4-35B-A3B-NInfer/tree/c2c71ee14785204f649d88cf44e292bbbc1ed898) 单文件 34,205,684,228 字节。SHA-256 为 `7bc003cc38e087cd948caba1e297236577c14c076fbd853503aee3589530c072`。无需额外下载 ngram 覆盖表。文件包含 NVFP4 专家、FP8 投影、NF4 PLE 表、视觉编码器和 DFlash2。
- 本次 5090 默认 DNS 解析的 Hugging Face 地址超时。优先正常解析。若复现该问题，可为 curl 指定已核验可达的 CDN 地址，仍校验域名、TLS 和完整文件哈希。本次可达地址如下，可能失效。

```bash
export HF_ADDR=108.138.246.67,18.164.174.118
export CAS_ADDR=3.168.86.62,3.168.86.92,3.168.86.69,3.168.86.41
python3 download.py
```

分片为 128 MiB。若下载失败，查看 progress.log，并用 du -sh parts 检查进度。下载时不要另开第二份。哈希校验失败时保留分片，检查镜像是否正确响应 Range。只在完整校验通过后才会生成正式文件名。

## 运行须知

- 构建目标为 rtx5090-release / sm_120a，仅编译 ninfer-serve。若最后链接缺 libcuda.so.1 或 cuTensorMapEncodeTiled，确保构建阶段的 docker run 也带 --gpus device=0。保留 src/build 可增量重试。
- 与其他模型服务隔离，服务容器使用宿主网络，只监听 127.0.0.1:18784。若同名容器已退出，先检查日志，再用 serve.sh stop 清理该实例。默认不设置自动重启。
- 建议同时检查 docker logs 和 nvidia-smi。投机解码参数是候选上限，短 JSON 的延迟还受图像预处理、首 Token 及主模型验证影响。
- replay.py 按先前 Qwen3 的 decisions.jsonl 逐张重放 PNG，走流式接口，首个非空 content 计为首输出，直到 DONE 为完整请求。case.sh 实际策略走非流式请求。复用旧样本不等于完成新一轮仿真。
- 在 ninfer 目录用 `../ruabench/src/.venv-isaac/bin/python compare.py "$off" "$rt"` 合成两次有效评测的 compare.mp4，保存在实时目录。off 和 rt 指向相应 runs 下的回合目录。需要 Noto Sans CJK 字体。

## 本机验证

- 2026-12-25 已通过构建、权重校验、纯文本与图像自测。engine ready 用时 14.3 秒，GPU 权重 20.2 GiB，Host PLE 10.7 GiB，另有 8.56 GiB 主机上下文池。显存采样为服务就绪后已用 22,773 MiB，离线仿真并行已用 27,277 MiB。采样值并非峰值。
- 服务配置见 scripts/qwen4.toml。接口为 OpenAI Chat Completions，`reasoning_effort="none"`。启动后先检查日志中的 PLE placement、vision、engine ready，再使用真实图片。不要把关闭思考的 warm cache 测试当成新帧延迟。
- RUABench 要求输出目录为空。case.sh 将临时策略放在同级的 .agent 目录，原始 qagent 及原模型配置保留不变。复跑会产生新运行编号。
- 评测证据位于仓库 tests/ruabench/qwen4-35b-a3b-ninfer。若重建环境，可用仓库中提供的 smoke 图片执行 python3 smoke.py /path/to/parcel5.png。replay.py 需要原始评测目录及每张 PNG。
