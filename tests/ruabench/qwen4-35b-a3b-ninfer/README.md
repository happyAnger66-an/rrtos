# Qwen4-35B-A3B · NInfer · Panda

[C-TR-02 连续分拣 · 离线 2/5，实时 0/5，含独立夹爪复核补测](cases/C-TR-02/README.md)

[P0-2 实时评测 · 1/5 → 1/5](cases/C-TR-01/p0-2-realtime/README.md)

[P0-2 · 524 张离线读号对照，44 → 159 张正确](cases/C-TR-01/p0-2-ocr/README.md)

[P0-1 短等待复测 · 1/5 成功，目标复查间隔中位数 400 ms](cases/C-TR-01/p0-1-wait5/README.md)

[多 seed 实时评测 · 0/5 成功，P50 55.76 ms，P95 63.88 ms](cases/C-TR-01/realtime-seeds-1-5/README.md)

[5 号包裹入篮](cases/C-TR-01/seed0/README.md) · [同步录像](cases/C-TR-01/seed0/compare.mp4) · [部署 Skill](../../../.agents/skills/deploy-ninfer-qwen4-5090/SKILL.md)

RTX 5090 单卡，RUABench 0.2.0，Isaac Sim 5.1，warehouse，C-TR-01，seed 0。官方评测环境，使用自定义 Agent。模型根据候选图和指令读出数字，选择 WAIT 或 PICK。候选提取、运动预测和关节轨迹由 [本地策略](../../../agent/ruabench/grasp.py) 负责。物理 200 Hz，控制 20 Hz。程序在抓取时提交 212 步轨迹。

NInfer 使用 NF4 Host PLE，FP8 KV，DFlash2 K=7，视觉开启，单并发 8192 上下文。请求关闭思考，温度 0，最多 64 个输出 token。详见 [实际部署配置](../../../.agents/skills/deploy-ninfer-qwen4-5090/scripts/qwen4.toml)。
