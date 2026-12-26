# RRTOS 测试记录

[机器人开发固定回归 · RUABench 五任务](ruabench/README.md)

按 **数据集 → 模型 → cases → 任务 → 运行编号** 查找。点击模型查看运行环境、配置和复现命令，点击任务查看证据和结论。

| 数据集 | 模型或控制方式 | Case | 实测结果 | 视频 |
|---|---|---|---|---|
| OSWorld-50 | [Qwen3-VL-8B-Instruct-FP8](osworld-50/qwen3-vl-8b-instruct-fp8/README.md) | [设置 UTC 时区](osworld-50/qwen3-vl-8b-instruct-fp8/cases/utc-timezone/svc_2_096998/README.md) | 0 分，12 次操作，36.56 s | [动作回放 · 39.58 s](osworld-50/qwen3-vl-8b-instruct-fp8/cases/utc-timezone/svc_2_096998/replay.mp4) |
| RUABench 环境 | [固定关节指令](ruabench/no-policy/README.md) | [Panda 关节与相机](ruabench/no-policy/cases/panda-joint-camera/rmtKQy/README.md) | 通过，75 步，首关节误差 0.00048 rad | [慢放 · 7.5 s](ruabench/no-policy/cases/panda-joint-camera/rmtKQy/replay.mp4) |
| RUABench | [未接策略](ruabench/no-policy/README.md) | [C-TR-01 抓包裹](ruabench/no-policy/cases/C-TR-01/README.md) | 官方资产缺失，未运行 | 无 |
| RUABench | Qwen4-35B-A3B · NInfer | [C-TR-01 · P0-1 短等待](ruabench/qwen4-35b-a3b-ninfer/cases/C-TR-01/p0-1-wait5/README.md) | 目标复查中位数 6.15 → 0.40 秒 | [修改前后分屏](ruabench/qwen4-35b-a3b-ninfer/cases/C-TR-01/p0-1-wait5/compare.mp4) |
| 自建视觉定位 | [Qwen3-VL-8B-Instruct-FP8](visual-grounding/qwen3-vl-8b-instruct-fp8/README.md) | [点击蓝色矩形](visual-grounding/qwen3-vl-8b-instruct-fp8/cases/blue-rectangle/README.md) | 单帧坐标命中 | 单图测试 |

以上均为单例记录。尚无两套基准的全量成功率。环境检查与模型得分分开统计。

## 新增记录

1. 在 `tests/<dataset>/<model>/README.md` 记录模型、精度、依赖版本、硬件、参数、执行命令和结果汇总。未使用策略模型时用 `no-policy`。
2. 在 `cases/<task>/<run-id>/` 存放 [Case 记录](CASE_TEMPLATE.md)、可公开的评分文件和 `replay.mp4`。复测新建运行目录，保留旧结果。未启动的任务只写任务说明。
3. 在本页增加索引。注明视频来源、倍速和时间口径。单帧测试可用图片。提交前检查画面和日志中的隐私信息，排除密钥、权重和磁盘镜像。

4. 代码改动影响结果或行为时，在同一行链接同场景、同 seed 的修改前和修改后录像，保留原始失败片段。优先附按仿真时间对齐的分屏视频，注明参数变化、关键时刻和不可比因素。缺少旧录像时注明原因。
[视觉定位测试入口](test_model.py) · [项目首页](../README.md)
