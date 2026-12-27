# 架构参考

[返回文档目录](../../README.md) · [RRTOS 系统设计](../index.html) · [双工协议草案](../realtime.proto)

这里收录外部项目的架构、实现与可借鉴的能力。上游发布数据、本地观察和 RRTOS 的设计建议分别以各文档中的说明为准。

| 设计问题 | 参考实现 | 重点章节 |
|---|---|---|
| 模型、技能和设备怎样分工？ | [ORA](ORA.html) | [动作准入与抓取效果验证](ORA.html#skills) · [打断边界](ORA.html#rt) · [RRTOS 架构建议](ORA.html#design) |
| 技能执行期间怎样取消、观测和恢复？ | [RPent Agent Runtime](RPent-runtime.md) | Planner、Toolkit、执行线程、取消传播与 RUABench 接入 |
| 如何让观测和动作并行？ | [Skydive 架构拆解](skydive/architecture.html) | 连续输入、时延重叠、模型计算与执行反馈 |
| 客户端和云端各做什么？ | [Skydive 本机实测](skydive/Skydive.html) | [Mac 端单会话分析](skydive/mac-analysis.html) · [本地验证页面](skydive/probe.html) |
| 五项机器人任务要组合哪些能力？ | [UltraFast Embodied 与 RUABench](ultrafast-ruabench.html) | 感知、空间定位、规划、控制与模型选型 |

评测环境与打榜规则见 [RUABench 评测协议](../../benchmarks/RUABench.html)。开发和验收以 [RRTOS 评审流程](../../../AGENTS.md) 为准。
