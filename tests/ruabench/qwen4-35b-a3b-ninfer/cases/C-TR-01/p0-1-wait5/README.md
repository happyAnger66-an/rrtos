# C-TR-01 · P0-1 短等待对照

**复查变快，尚未验证短等待能提高入篮率。** 唯一成功的 seed 2 在 0.05 秒首次送检就读出 4，直接生成 212 步抓取轨迹。旧回合在 0 秒首检未读出编号。两轮首帧时刻不同，成功发生在短等待生效之前。

**[播放修改前后分屏对比 · 94 秒](compare.mp4)**　左侧原版，右侧 P0-1。[原版失败合集](../realtime-seeds-1-5/failures.mp4)

每组从相同仿真时刻开始，关键片段按 1× 播放，结尾定格展示评分。Seed 1–5 分别从 00:00、00:12.8、00:25.6、00:50.2、01:09.4 开始。看复查频率选 Seed 1，看抓取结果选 Seed 2。

[原始对照组](../realtime-seeds-1-5/README.md) · [统计结果](summary.json) · [复算脚本](compare.py) · [策略](../../../../../../agent/ruabench/grasp.py)

| 指标 | 原始 120 步 | 候选区 5 步 |
|---|---:|---:|
| 有效回合 | 5 | 5 |
| 成功入篮 | 0 | 1 |
| 同一目标相邻送检间隔中位数 | 6150 ms | 400 ms |
| 目标送检帧数 | 10 | 133 |
| 全部候选 HTTP 请求 | 38 | 524 |
| HTTP P50 / P95 | 55.76 / 63.88 ms | 50.99 / 58.17 ms |

| Seed | 修改前 · 120 步 | 修改后 · 5 步 | 目标 | 送检帧数变化 | 读数与结果 | 分数 |
|---|---|---|---|---:|---|---:|
| 1 | [原版失败](../realtime-seeds-1-5/seed1/clip.mp4) | [P0-1](seed1/clip.mp4) | 1 号背面纸箱 | 1 → 16 | 16 次未读出，超时 | 0 |
| 2 | [原版失败](../realtime-seeds-1-5/seed2/clip.mp4) | [P0-1](seed2/clip.mp4) | 4 号正面纸箱 | 1 → 1 | 首次读对，入篮 | 100 |
| 3 | [原版失败](../realtime-seeds-1-5/seed3/clip.mp4) | [P0-1](seed3/clip.mp4) | 2 号背面纸箱 | 3 → 44 | 44 次未读出，超时 | 0 |
| 4 | [原版失败](../realtime-seeds-1-5/seed4/clip.mp4) | [P0-1](seed4/clip.mp4) | 3 号圆筒 | 2 → 29 | 29 次未读出，超时 | 0 |
| 5 | [原版失败](../realtime-seeds-1-5/seed5/clip.mp4) | [P0-1](seed5/clip.mp4) | 4 号圆筒 | 3 → 43 | 39 次未读出，4 次误读为 1，超时 | 0 |

四次超时均未提交抓取。更频繁地询问模型使请求量增加到 13.8 倍。建议先离线重放已有裁剪，对比独立读号与原提示。背面缺乏信息时需要换视角。

## 复现与口径

单卡 RTX 5090，RUABench 0.2.0，warehouse，实时 1×，20 Hz，Qwen4-35B-A3B + NInfer。沿用原模型、提示、裁剪、匹配和抓取轨迹。只有候选进入区间后将等待上限设为 5 步，区外仍为 120 步。等待时间外还有推理与调度时间。设置 RUA_CANDIDATE_WAIT_STEPS=120 可恢复旧策略。

5090 的 /home/ubuntu/zhangxiaoan/ninfer 下运行 RUA_CANDIDATE_WAIT_STEPS=5 bash series-p01.sh 1 2 3 4 5。本轮日志目录为 series-g4Cprz，使用 ../ruabench/qagent/grasp-p01.py 独立副本，原 qagent/grasp.py 保留。各 seed 目录保存 result.json、decisions.jsonl、analysis.json 和关键录像，完整录像在远端 ../ruabench/runs/ 对应 analysis.json 的 run 目录下。

目标身份按仿真位置事后就近匹配，密集时可能有误差。每个 seed 内目标按不同仿真时间去重，合并相邻间隔计算中位数，旧组 5 个间隔，新组 128 个。HTTP 延迟按所有请求合并计算，包括非目标候选。用 python3 compare.py 复算，用 shasum -a 256 -c SHA256SUMS 校验原始材料。
