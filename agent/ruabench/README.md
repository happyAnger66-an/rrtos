# RUABench · Panda 策略边界

| 任务 | 入口 | 基线 |
|---|---|---|
| C-TR-01 | [grasp.py](grasp.py) | 模型读号与选择技能，本地核对目标编号 |
| C-TR-02 | [sort_parcels.py](sort_parcels.py) | Qwen4 抓前识别，提起后联合视觉与开度复核，本地执行取放 |

## C-TR-02 的抓后决策

第一次请求发送腕部目标裁剪图，返回 BOX 或 TUBE 后执行抓取。第二次请求发送抓前裁剪图、抓后腕部图、闭合指令和实测开度。0 和 80 mm 描述 Panda 的开合行程。代码不根据开度判断是否夹住或推断类别。

Qwen4 返回 BOX 或 TUBE 就按复核类别放置，返回 EMPTY 或其他内容则回位。误判空抓可能导致释放已夹住的物体。深度候选筛选、带速预测和放置轨迹仍依赖工位几何。

[实时五轮对照及录像](../../tests/ruabench/qwen4-35b-a3b-ninfer/cases/C-TR-02/fusion/README.md) · 历史阈值实验见提交 7cbc63d。
