# RUABench · 无策略模型

| 项目 | 环境与配置 |
|---|---|
| 主机 | Ubuntu 22.04、RTX 5090、580.142、Vulkan 无头渲染 |
| 软件 | Python 3.11.14、PyTorch 2.7.0+cu128、Isaac Sim 5.1.0、Isaac Lab v2.3.2 |
| RUABench | 0.2.0，提交 e1cbd5195d1995bdc1510078a3df0c41d07a3f79，5 个原生模块可加载 |
| 控制 | 固定关节目标，读取 RUABench Panda 配置，未调用 VLA 或云端模型 |

[独立 Panda 测试](cases/panda-joint-camera/rmtKQy/README.md)通过。[官方 C-TR-01](cases/C-TR-01/README.md)缺少场景资产，暂无正式任务得分。

在 5090 的 `/home/ubuntu/zhangxiaoan/ruabench` 下执行 `./panda.sh` 可复测关节和画面，默认只输出末帧。官方任务入口为 `./smoke.sh`。[部署说明与已知依赖冲突](../../../env/ruabench/README.md)
