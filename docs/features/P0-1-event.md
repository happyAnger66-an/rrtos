# P0-1 补测 · 运动目标在场时能否看到

已评审通过 v1 · [用例](../../tests/ruabench/no-policy/cases/BASKET-RECOVER-01/TEST_PLAN.md)

筛选范围为 RUABench e1cbd51 的 73 项任务。优先现有单臂夹爪、可独立发生的事件、可核对的时间和短回合。一次只验证一个收益。

| 场景 | 能直接检验什么 | 限制 |
|---|---|---|
| BASKET-RECOVER-01 连续接球 | 球滚出前收到几帧、还剩多少处理时间 | 首选。有效接球需要另外开发夹爪拦球和入篮策略 |
| W-U14 执行中改订单 | 第 30 秒屏幕换页后，多久能看到新单 | 备用。新单持续显示，适合后续测取消旧动作 |
| W-U08 移动纸张盖章 | 追踪标框，盖章时位置偏差 | 需先完成持章与按压，适合轨迹修正阶段 |
| C-TR-02 连续分拣 | 贴壁、相邻物体下的空抓与恢复 | 保留为整体成功率回归 |

设计采用同一个 5090 上的 RUABench 实时环境和 RPent 接口。B 仅在动作段边界读图，C 同时持续读 RGB-D 与状态。两组发送相同的 115 点关节保持段，不调用模型、不移动篮子。以固定外部视角为主。记录实际到达的图像时间戳与帧号，离线核对录像和官方事件。真值仅用于事后评分。保留独立测试入口，不改 C-TR-02。

### 评分核对

[任务配置](/Users/zhangxiaoan/codes/RlInfra/RUABench/ruabench/task/config/motion_prediction/catch_balls_single/task.yaml)规定第 3 秒首次发球，随后每 10 秒一球，最多 5 球。漏掉 3 球可提前失败。[评分逻辑](/Users/zhangxiaoan/codes/RlInfra/RUABench/ruabench/task/shared/domain/basket_recovery.py#L237)要求夹爪确实抓过球、球在篮内稳定且已脱离机械臂。前三个回收球各 30 分，最终稳定 10 分。仅看见球不给任务分。

[三组实测、逐球数据与对照录像](../../tests/ruabench/no-policy/cases/BASKET-RECOVER-01/README.md)
