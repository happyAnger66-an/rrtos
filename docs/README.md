# RRTOS 文档

[系统设计](design/index.html) · [架构参考](design/references/README.md) · [五项固定回归](../tests/ruabench/regression.json) · [最近的离线与实时对照](reports/P0-4-results.md)

## 设计系统

| 要解决的问题 | 文档 |
|---|---|
| Env、Agent、推理服务如何并发协作？ | [全双工实时交互架构](design/index.html) · [完整设计快照，2026-12-24](design/full-20261224.html) |
| 如何部署私有推理、管理会话和 KV 缓存？ | [私有实时推理方案](design/private-runtime.html) · [Markdown 版](design/private-runtime.md) |
| 观测、动作、撤销与回执如何传递？ | [双工协议草案](design/realtime.proto) |
| 上游项目有哪些可复用的设计？ | [架构参考目录](design/references/README.md) · [ORA](design/references/ORA.html) · [RPent](design/references/RPent-runtime.md) · [Skydive](design/references/skydive/architecture.html) · [UltraFast](design/references/ultrafast-ruabench.html) |

## 选择评测任务

| 用途 | 文档 |
|---|---|
| 比较评测集和榜单 | [机器人评测选型](benchmarks/robot-benchmarks.html) |
| 理解评测协议、控制接口和提交规则 | [RUABench 从仿真闭环到榜单提交](benchmarks/RUABench.html) |
| 挑选动态任务和固定回归 | [RUABench 73 项任务](benchmarks/ruabench-cases.html) · [CSV](benchmarks/ruabench-cases.csv) · [当前固定清单](../tests/ruabench/regression.json) |
| 估算运行成本 | [机器人与桌面评测时间预算](benchmarks/benchmark-budget.html) · [RUABench 预算明细](benchmarks/RUABench-budgets.csv) |

## 评审开发方案

开发方案放在 `features/`，对应测试用例与逐轮证据放在 [tests](../tests/README.md)，两边互相链接。参见[开发与评审流程](../AGENTS.md)。

| 阶段 | 开发方案 |
|---|---|
| P0-1 | [连续分拣时持续观测](features/C-TR-02-P0-1.md) · [捕获运动目标](features/P0-1-event.md) |
| P0-2 | [接球轨迹预测、打断与接续](features/BASKET-RECOVER-01-P0-2.md) |
| P0-3 | [末端空间动作序列](features/BASKET-RECOVER-01-P0-3.md) · [定位和预测离线重放](features/BASKET-RECOVER-01-P0-3-1.md) |
| P0-3.2 / 3.3 | [π0.5 连续接球](features/BASKET-RECOVER-01-P0-3-2.md) · [多任务短段执行与异步推理](features/PI05-P0-3-3.md) |
| P0-4 | [PUMA 与 Molmo2 的离线、实时配对实验](features/PUMA-MOLMO2-P0-4.md) |

## 查看结果与复现基线

- [P0-4 实验报告](reports/P0-4-results.md) · [51 秒对比视频](reports/P0-4.mp4) · [部署说明](../env/p04/README.md)
- [RUABench 回归记录](../tests/ruabench/README.md) · [DOMINO 配对录像](../tests/domino/puma/cases/multi-task/p0-4/README.md)
- [5090 桌面基线原始部署说明](baseline/server-original.md) · [OSWorld 时区任务录像](baseline/OSWorld-UTC.mp4)

归档时，自研架构与协议放在 `design/`，外部实现分析放在 `design/references/`，评测协议和选型资料放在 `benchmarks/`。跨任务实验汇总与配套视频放在 `reports/`，历史部署基线放在 `baseline/`。
