# P0-2 · 实时成功率 1/5 → 1/5

五个相同种子均有效。两组仅 seed 2 成功，平均得分均为 20/100。默认继续使用 joint。

[分屏录像 · 92.9 秒](compare.mp4) · [Seed 5 误触发 · 2.75 秒](seed5/early.mp4) · [官方指标](summary.json) · [离线读号](../p0-2-ocr/README.md)

| Seed | P0-1 | P0-2 | 结果 |
|---|---|---|---|
| 1 | [0](../p0-1-wait5/seed1/clip.mp4) | [0](seed1/clip.mp4) | 17 帧目标未命中 |
| 2 | [100](../p0-1-wait5/seed2/clip.mp4) | [100](seed2/clip.mp4) | 完成时间 9.95 → 9.90 秒 |
| 3 | [0](../p0-1-wait5/seed3/clip.mp4) | [0](seed3/clip.mp4) | 44 帧目标未命中 |
| 4 | [0](../p0-1-wait5/seed4/clip.mp4) | [0](seed4/clip.mp4) | 27 帧目标未命中 |
| 5 | [0](../p0-1-wait5/seed5/clip.mp4) | [0](seed5/clip.mp4) | 目标送检从 43 帧降至 0 |

官方目标拦截、入篮支撑、稳定释放、保留其他包裹、完成五项均为 1/5 → 1/5。抓取提交从 1 增至 2。HTTP P50/P95 从 50.99/58.17 降至 40.71/42.77 ms。两批输入不同，读号准确率看离线同图测试。

分屏按仿真时间对齐目标窗口，1× 关键片段，末尾定格。Seed 5 更早的错误见单独录像。[原图](seed5/t000275-0.png)返回 4，候选 Y 为 −0.131 m，5 号圆筒为 −0.129 m，真正的 4 号为 −1.066 m。策略提交 212 步后设置 done，13.55 秒请求结束，目标在 39.1 秒才进入候选区。官方判为 160 秒超时。这里只确认错误指令，未确认抓起圆筒。

5090 Qwen4 + NInfer，C-TR-01 warehouse 实时 1×，20 Hz。用当前 grasp.py 和部署脚本执行 RUA_READ_MODE=ocr RUA_CANDIDATE_WAIT_STEPS=5 bash series.sh 1 2 3 4 5。实际用隔离副本 grasp-p02.py 和 series-p02.sh，日志 ninfer/series-hbPfF5。python3 compare.py 复算，video.py 在 5090 批次目录合成。小样本不能推断总体成功率。
