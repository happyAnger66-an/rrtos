# OSWorld-50 · Qwen3-VL-8B-Instruct-FP8

[时区任务记录](cases/utc-timezone/svc_2_096998/README.md) · [视频](cases/utc-timezone/svc_2_096998/replay.mp4)

| 项目 | 基线配置 |
|---|---|
| 主机 | Ubuntu 22.04.5、i9-14900KF、125 GiB RAM、RTX 5090、驱动 580.142 |
| 环境 | CUA-Speedrun 0.3.14、Gym-Anything、QEMU 6.2 / KVM、Ubuntu 桌面 1920×1080 |
| 数据集 | 从 OSWorld-50 取 1 题，osworld-smoke 0.1.1。镜像启动服务名修正为 osworld.service |
| 推理 | ModelScope FP8 权重，vLLM 0.11.2、PyTorch 2.9.0+cu128，单并发，eager，显存比例 0.56 |
| 上下文 | 12288 tokens，当前截图 + 最多 4 轮历史，最多 5 张图，每图像素上限 1003520 |
| 动作 | 同步请求，temperature 0，输出上限 1500 tokens，单例上限 12 步，全量每题上限 100 步 |

**结果**　单例评分 0。模型能打开设置，但重复误点。未执行其余 49 题。

在 5090 的仓库根目录执行。需先按[部署说明](../../../README.md)启动本机推理服务。命令使用同一任务，随机种子可能变化。

```bash
export RRTOS_HOME=/home/ubuntu/zhangxiaoan/cua-speedrun
./run.sh smoke
```

[Agent](../../../agent/agent.py) · [推理脚本](../../../inference/serve.sh) · [任务清单](../../../env/manifests/smoke.yaml)
