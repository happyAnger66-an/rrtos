# P0-3.2 · π0.5 原始策略能否连续接球？

**用户已评审通过｜P0-3.2**　[测试用例](../../tests/ruabench/pi05-openpi/cases/BASKET-RECOVER-01/p0-3-2-baseline/TEST_PLAN.md) · [P0-2 历史录像与结果](../../tests/ruabench/no-policy/cases/BASKET-RECOVER-01/p0-2-intercept/README.md) · [P0-3.1 九窗诊断](../../tests/ruabench/qwen4-35b-a3b-ninfer/cases/BASKET-RECOVER-01/p0-3-1-replay/README.md)

**本轮只引入一个新策略。** 使用已部署的 OpenPI 和 RUABench 官方 Panda 微调 π0.5，在 BASKET-RECOVER-01 中完整跑 6 个闭环回合。原始能力指该检查点通过官方适配器直接决策的表现，不能据此推断通用基础模型或未见任务的泛化能力。

[实测与录像](../../tests/ruabench/pi05-openpi/cases/BASKET-RECOVER-01/p0-3-2-baseline/README.md)　六轮有效，离线抓到 1/9，实时 0/9，均未入篮。历史为 home，本次为 warehouse。

## 1　三个问题与对照

|问题|对照|重点证据|
|---|---|---|
|给模型充分计算时间，它能独立拦截、抓持、搬运和释放吗？|π0.5 离线，Seed 1–3|每球最近距离、夹爪开合、抓到、稳定入篮和 R1–R4|
|环境持续运动时损失出现在哪里？|同 Seed 实时减离线|发球速度、首次动作与闭合时刻、观测年龄、动作块实际执行长度|
|原始学习策略能否替代专用控制？|π0.5 实时分别减历史 P0-2 A、B、C|主看 A 与 C，B 补充失败参照。按同一官方口径报差值|

这里的离线是仿真闭环，模型推理时暂停仿真。P0-3.1 的九张拼图缺腕部图、动作后的反馈与后续发球，不能用于本轮判分。仅复用 P0-2 已归档的九个实时回合，不重跑历史控制器。

## 2　固定系统与信息边界

```text
RUABench · warehouse · Panda
  外部 RGB + 腕部 RGB + 8 维本体 + 官方任务指令
                 │  官方 π0.5 客户端 / WebSocket
                 ▼
  OpenPI · pi05_rbench_panda · 驻留并预热
                 │  50 × 8 关节与夹爪动作块
                 ▼
  官方调度与执行 20 Hz ────→ 新观测进入下一次策略调用
                 └──────→ 只读日志、录像、判分 ──→ 回合结束后分析
```

- RTX 5090 单卡，RUABench e1cbd51、OpenPI 948ebd40、Panda 官方权重及随附归一化统计，复用 [上次部署](../../tests/ruabench/pi05-openpi/README.md) 和 18780 服务。核验实际版本、非空权重、模型元数据和随机数设置。之前的包裹测试只证明接口已通。
- 对照源码为 policy/vla/pi05/panda_8dof.yaml、server.py、ruabench/task/config/motion_prediction/catch_balls_single/task.yaml、ruabench/task/shared/domain/basket_recovery.py。保留官方默认指令、相机、控制范围、夹爪裁剪、策略采样和队列。确认非空真实模型，防止空模型原地保持被当作测试。
- 禁用 Qwen4、APEX、手工接球提示、球心检测、目标坐标、外推、IK、动作拼接、重试和自研打断。P0-2 仅作对照。仿真真值、发射事件、历史结果仅供事后评分，绝不反馈到策略。
- 不手工指定每块只执行若干步。50 点对应 2.5 s 计划跨度。统计实际消费步数、前后块重叠、空档和未执行部分，区分官方调度与模型能力。

## 3　两种时序

```text
离线  仿真      采图 ── 暂停推进 ── 执行动作 ── 采图
      策略              生成动作块
实时  仿真      采图 ── 小球继续运动 ── 执行可用动作 ── 新观测
      策略              生成动作块       ↑
      分析      t采集 ───────────────── t该块首个实执行点
```

时序为逻辑示意，实际请求与执行是否并发、队列是否等待以日志为准。主比较保持相同模型和配置，仅切换 difficulty。单服务串行六轮，预定 O1 → R1 → R2 → O2 → O3 → R3，O 为 offline，R 为 realtime。每轮新建环境和策略会话，核对状态复位。预热排除在正式统计之外；不根据首轮成绩调整参数。

## 4　开发改动

|位置|评审通过后拟做|
|---|---|
|env/ruabench/pi05|独立接球入口，共用原服务。原 bench.sh 写死 C-TR-01、Seed 0 和指令含数字 5 的断言，接球入口改验 task_id、seed、模式、有效性和策略调用。原包裹路径保留|
|本用例目录|六轮调度与唯一输出目录、日志关联、逐球分析、聚合与对比录像。原 stats.py 引用 parcel_0，不能直接用于球|
|历史数据|只读导入 P0-2 summary.json、shots.csv 和各轮 result.json；不混用 Qwen4 请求耗时或 P0-2 局部计算时间|

拟调用官方入口，参数模板如下。服务元数据、检查点与实际场景一致后运行。

```bash
python -m ruabench eval vla pi05 \
  --task BASKET-RECOVER-01 --scene warehouse --seed "$SEED" \
  --difficulty "$MODE" --endpoint ws://127.0.0.1:18780 \
  --checkpoint ruabench-panda-pi05-h50 --output "$OUT"
```

## 5　隔离与回退

- 预检 GPU 和端口。若本项目 NInfer 占用显存导致无法共驻，拟临时停止该服务，记录原状态并在结束或异常退出时恢复和检查；不停止其他作业。若仍不足，保留诊断并暂停，不改权重、画质或任务。
- 单轮基础设施无效才允许同配置补跑一次，保留两次目录。真实失败、超时、低分、抓空和关节越限不作为挑选重跑理由。计时或录像缺失优先从原始证据重建，无法恢复则明确未验收。
- 固定 Seed 不能保证球速、碰撞和遮挡完全一致。离线与实时差距只作现象诊断。若离线就无法拦截，优先查策略输入和技能覆盖；若离线抓到而实时错过，再评审提前推理、缩短提交段或打断。若两者均能抓到但入篮差，优先查搬运与释放。此轮不实施这些优化。
