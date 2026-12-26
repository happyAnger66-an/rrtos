# C-TR-02 · 传送带连续分拣

[P0-1 动作执行期间持续观测 · 三组实时回放](p0-1-observation/README.md)

新增 [Qwen4 视觉与夹爪状态联合复核 · 实时五轮对照](fusion/README.md)。以下为历史策略。

**相同的 5 个 seed，离线 2/5，实时 0/5。** 10 轮均有效，均未报告关节越界。成功要求两箱两筒全部进入正确篮筐并同时稳定。离线成功回合平均用时 89.28 仿真秒，实时无成功耗时样本。五个 seed 是本地回归，不能外推到官方完整榜单。

## 逐轮回放

按仿真时间对齐，左离线，右实时 1×，视频 4 倍速。短回合结束后定格。上方分数及下方件数是最终值。每个分数链接到原始官方结果。

| Seed | 离线 | 实时 | 正确入篮件数 | 复盘 |
|---|---:|---:|---|---|
| [1](seed1/compare.mp4) | [100](seed1/offline/result.json) | [72](seed1/realtime/result.json) | 4 → 3 | 第四件圆筒在[离线帧](seed1/offline/t008400.png)被读为 TUBE，[实时帧](seed1/realtime/t008455.png)被读为 BOX，放错篮。视频约 21 秒。 |
| [2](seed2/compare.mp4) | [100](seed2/offline/result.json) | [68](seed2/realtime/result.json) | 4 → 3 | 实时约 57 秒识别圆筒后抓空。视频约 14 秒。 |
| [3](seed3/compare.mp4) | [45](seed3/offline/result.json) | [45](seed3/realtime/result.json) | 2 → 2 | 两种模式都提离两筒。相邻纸箱抓空后未再次触发纸箱抓取。 |
| [4](seed4/compare.mp4) | [5](seed4/offline/result.json) | [0](seed4/realtime/result.json) | 0 → 0 | 离线只提离一个圆筒，实时五次尝试夹爪均空。 |
| [5](seed5/compare.mp4) | [68](seed5/offline/result.json) | [27](seed5/realtime/result.json) | 3 → 1 | 实时两筒提离，仅一筒入篮，两次纸箱尝试均抓空。 |

## 官方子任务得分

按五轮平均。正确入篮每件 18 分。首件和第二件提离按同类数量计分，与具体物体 ID 无关。

| 评分项 | 满分 | 离线 | 实时 |
|---|---:|---:|---:|
| 纸箱提离，第一件 + 第二件 | 5 + 4 | 3 + 1.6 | 2 + 1.6 |
| 圆筒提离，第一件 + 第二件 | 5 + 4 | 5 + 3.2 | 4 + 2.4 |
| 纸箱入右篮，red + red2 | 18 + 18 | 10.8 + 7.2 | 7.2 + 7.2 |
| 圆筒入左篮，blue + blue2 | 18 + 18 | 14.4 + 14.4 | 3.6 + 14.4 |
| 四件同时满足最终条件 | 10 | 4 | 0 |
| 总分 | 100 | 63.6 | 42.4 |

离线合计提离 14/20、入篮 13/20，实时提离 11/20、入篮 9/20。两组各 20 次模型调用。HTTP P50/P95 分别为 38.47/42.67 和 42.17/51.55 ms，不含裁剪、规划、物理执行。策略每次只识别一个候选，提交动作段后等待，无法在段内更新。帧、物理轨迹和分类结果都可能变化，不能把 21.2 分差全部归因于模型时延。

## 适配与复现

[策略](../../../../../agent/ruabench/sort_parcels.py) 使用腕部 RGB-D、相机标定和机械臂状态。深度筛选移动候选，Qwen4 识别 BOX 或 TUBE。按已知工位几何与带速 0.022 m/s 预估拦截位置，复用 Panda IK，以 20 Hz 执行。提起后检查开度，空抓回观测位。放置次数只用于选择落点，实际成功以官方判定为准。策略未读取评测真值。

[首版与腕部版离线对照](before.mp4) · 首版 Seed 1 [离线](pilot/offline.json)和[实时](pilot/realtime.json)均 46 分。外箱盖遮挡外部视角。改为腕部视角后也调整了拦截区间、路径和回位动作，不能把变化单独归因于相机。

RTX 5090，RUABench e1cbd51，warehouse，Isaac Sim 5.1，Qwen4-35B-A3B + NInfer，温度 0，关闭思考，最长 12 tokens。使用已安装的 RUABench 与 18784 端口的模型服务。以下命令使用历史提交 7cbc63d 的策略和脚本。在 5090 的 /home/ubuntu/zhangxiaoan/ruabench/sort 放置 grasp.py、sort_parcels.py 和 [run-sort.sh](../../../../../env/ruabench/run-sort.sh)。每次使用新的运行前缀。

```bash
bash sort/run-sort.sh sort-repeat 1 2 3 4 5
SORT_VERIFY_GAP=1 bash sort/run-sort.sh sort-gap 1
```

服务器保留 runs/sort-c-{offline,realtime}-s{1..5} 的完整录像、裁剪和日志，首版前缀 sort-b，补测 sort-d。运行 [summarize.py](summarize.py) 从本目录复算 [summary.json](summary.json)，使用 shasum -a 256 -c SHA256SUMS 校验。视频脚本 render.py 接收两个原始运行目录和输出 MP4 路径，需 Isaac Python 环境中的 Pillow、imageio-ffmpeg 与 Noto Sans CJK 字体。

## 独立补测 · Seed 1 夹爪复核

[实时修改前后对照](diagnostic/compare.mp4) · [离线成绩](diagnostic/offline/result.json) · [实时成绩](diagnostic/realtime/result.json)

只在 SORT_VERIFY_GAP=1 时启用。抓稳后，开度 45–53 mm 按圆筒、60–69 mm 按纸箱复核，其余沿用模型判断。实时第 90.4 秒模型给出 BOX，开度 48.82 mm，改送圆筒篮。补测离线和实时都得 100 分，实时用时 94.75 仿真秒。视频中的抓取指令显示模型原始预测，复核见 [日志](diagnostic/realtime/decisions.jsonl)。阈值依赖本任务几何，仅复测一个已知失败样本，不计入五轮基线。
