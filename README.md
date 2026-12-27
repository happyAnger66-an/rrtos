# RRTOS · 单会话桌面操作基线

在 Ubuntu x86_64 上运行 CUA-Speedrun 0.3.14 与 OSWorld-50。Agent 按步读取虚拟桌面截图，通过本机 vLLM 调用 Qwen3-VL-8B-Instruct-FP8，解析完整动作后交给虚拟机执行。全双工和推理中追加观测属于后续设计。

[文档目录](docs/README.md) · [设计评审](docs/design/index.html) · [架构参考](docs/design/references/README.md) · [完整设计](docs/design/full-20261224.html) · [双工协议草案](docs/design/realtime.proto) · [Skydive 实测](docs/design/references/skydive/Skydive.html) · [评测预算](docs/benchmarks/benchmark-budget.html)

| 目录 | 维护内容 |
|---|---|
| [env](env/) | OSWorld 镜像准备、任务集生成、服务名称适配、任务清单和评测依赖 |
| [agent](agent/agent.py) | 基于 CUA-Speedrun 内置 qwen3vl 的观测、历史、动作解析与执行循环 |
| [inference](inference/) | ModelScope 权重清单与校验、vLLM 0.11.2 安装、服务启停 |
| [deploy](deploy/) | 共享路径、安装入口和本机检查 |
| [tests](tests/README.md) | 按数据集、模型和任务查看配置、结果与视频 |

[CUA-Speedrun](https://github.com/cua-speedrun/cua-speedrun) 内置 Gym-Anything 和 OSWorld 导入脚本。[vLLM](https://github.com/vllm-project/vllm) 负责模型执行。两者通过锁定版本安装，上游库源码保留在各自 Python 环境中。

## 复用现有 5090

在 5090 的仓库根目录用 Bash 执行。现有服务仅监听 127.0.0.1:18091。若服务未启动，先执行 ./inference/start.sh 并查看 "$BASE/logs/serve"。

```bash
export RRTOS_HOME=/home/ubuntu/zhangxiaoan/cua-speedrun
source deploy/env.sh
./deploy/status.sh
QWEN_TEMPERATURE=0 python -m tests.test_model
./run.sh smoke
```

全量评测执行 `./run.sh osworld-50`。单任务最多 12 步，全量每题最多 100 步，并发为 1。评测客户端使用 --no-gpu，独立模型服务使用 GPU。部分任务需要访问外部站点或下载素材。结果在 `$BASE/data/runs`。只在需要释放资源时执行 `./inference/stop.sh`，共享服务停止后会影响其他调用者。

## 新机安装

参考环境为 Ubuntu 22.04、Python 3.10、可读写 /dev/kvm 的用户和支持 CUDA 12.8 的 NVIDIA 驱动。管理员安装 qemu-system-x86、qemu-utils、libguestfs-tools、python3.10-venv、curl、unzip、git、build-essential，按需授予 KVM 权限。模型和镜像较大，建议预留 100 GiB。全新部署使用独立运行目录，勿对已部署的环境重复执行安装。

```bash
export RRTOS_HOME="$PWD/.runtime"
./deploy/install.sh
source deploy/env.sh
./env/get_vm.sh
./env/prepare.sh
python inference/get_model.py
./inference/start.sh
# 等待服务就绪
./deploy/status.sh
QWEN_TEMPERATURE=0 python -m tests.test_model
./run.sh smoke
```

脚本从 ModelScope 获取镜像和权重并校验 SHA-256。安装还需访问 PyPI、PyTorch、Ubuntu 快照源和 uv 托管 Python 下载源。env/fetch_debs.py 可在运行目录内提前缓存制镜所需的 deb。评测和推理分别使用 .venv 与 .infer。

## 对照记录

- Git 标签 `baseline-5090` 保留迁移前的脚本，包括一次性下载工具和安装重试脚本。[原部署说明](docs/baseline/server-original.md) 中的路径仅适用于原目录。
- 本地任务集版本 0.1.1 修正了启动钩子中的服务名，镜像使用 osworld.service。任务与评分逻辑沿用上游。env/manifests 保存当时的任务顺序。
- 运行 `svc_2_096998` 完成了截图、推理、操作、评分闭环。Agent 重复点击，未完成 UTC 时区设置。[评分记录](tests/osworld-50/qwen3-vl-8b-instruct-fp8/cases/utc-timezone/svc_2_096998/summary.json) 为 0。没有全量 50 题成绩。
