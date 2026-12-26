# C-TR-02 · Qwen4 抓后联合复核

同一台 RTX 5090，Qwen4-35B-A3B + NInfer，实时 1×，每个 Seed 各跑一次。对照为[历史实时基线](../README.md)，使用抓前视觉分类和本地开度抓持检查，未开启按宽度分类。新策略把抓前裁剪和抓后腕部画面拼成一张图，附上闭合指令、实际开度和夹爪行程，由模型返回 EMPTY、BOX 或 TUBE。没有开度判断阈值。保留原有候选筛选和运动轨迹。

**成功 0/5 → 1/5，均分 42.4 → 48.0，提离 11/20 → 11/20，正确入篮 9/20 → 10/20。** 选择了已知失败样本，并用 Seed 1 调过提示词。实时轨迹会变化，无法从这五轮推断稳定收益。

## 逐轮回放

左侧历史基线，右侧联合复核。按仿真时间同步，4× 播放。字幕时间取策略观测时刻，分数和件数为最终结果。点击 Seed 播放视频。

| Seed | 得分 | 正确入篮 | 关键事件 |
|---|---:|---:|---|
| [1](seed1/compare.mp4) | 72 → 100 | 3 → 4 | 95.15 秒完成。抓前已识别全部四件，复核未改判。 |
| [2](seed2/compare.mp4) | 68 → 68 | 3 → 3 | [50.2 秒](seed2/check005020.png) 将纸箱纠正为圆筒。63.25 秒识别出空抓，仍少一件。 |
| [3](seed3/compare.mp4) | 45 → 27 | 2 → 1 | [5.95 秒](seed3/check000595.png) 将圆筒误改为纸箱。[21.4 秒](seed3/check002140.png) 空抓误报纸箱。 |
| [4](seed4/compare.mp4) | 0 → 0 | 0 → 0 | 四次均未提离，后两次误报持物。 |
| [5](seed5/compare.mp4) | 27 → 45 | 1 → 2 | 两筒入篮。88.85 秒误报抓到纸箱，整轮只尝试三次，基线四次。 |

## HTTP 耗时

从发出请求至解析响应。每次抓取的合计只加两次请求耗时，排除中间的机械运动、构图与规划。P95 使用线性插值。

| 范围 | 样本 | P50 / ms | P95 / ms |
|---|---:|---:|---:|
| 基线，每抓一次请求 | 20 | 42.17 | 51.55 |
| 新策略，抓前 | 18 | 42.34 | 44.89 |
| 新策略，抓后 | 18 | 53.29 | 54.22 |
| 新策略，所有单次请求 | 36 | 48.18 | 54.18 |
| 新策略，每抓两次合计 | 18 | 95.22 | 97.85 |

## 开度信息有帮助吗？

对照[仿真位置](audit.json)逐次核对，抓起的 11 件中有 10 件分类正确，7 次空抓只识别出 3 次。物体位置仅供事后分析。在线复核共答对 13/18。对同批图片[离线重放](replay.jsonl)，将开度数值替换为 unavailable 时答对 13/18，恢复数值时答对 10/18。同样提供开度，重放与在线有 8 次答案不同。每种条件只回放一次，无法分离开度贡献与输出波动。

[试跑](pilot/result.json)采用[原提示词](pilot/prompt.txt)，Seed 1 得 32 分。补充夹爪行程与指尖位置后固定提示词，重跑全部五轮。试跑不计入汇总。

## 复现

沿用上级目录的服务和环境。将当前 grasp.py、sort_parcels.py、run-sort.sh、上级 render.py 及此处的 collect.sh、audit.py、replay.py 放到 RUABench 根目录下的 sort-fusion。使用空的输出目录，历史基线前缀为 sort-c。

```bash
SORT_MODES=realtime SORT_DIR=$PWD/sort-fusion bash sort-fusion/run-sort.sh sort-fusion 1 2 3 4 5
bash sort-fusion/collect.sh
python3 sort-fusion/audit.py runs 5 > sort-fusion/audit.json
OUT=$PWD/sort-fusion/replayed PYTHONPATH=$PWD/sort-fusion:$PWD/src src/.venv-isaac/bin/python sort-fusion/replay.py runs > sort-fusion/replay.jsonl
```

在本目录运行 python3 report.py 复算[汇总和官方子项](summary.json)。人工核对标签只对应保存的这批轨迹，新运行需重新核对。
