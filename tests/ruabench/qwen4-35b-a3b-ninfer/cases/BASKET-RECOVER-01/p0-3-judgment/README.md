# P0-3 v3 · 连续接球 · Qwen4 原始 L3

**接球 0/9，入篮 0/9，整轮成功 0/3。** 三轮实时仿真有效。9 次都请求了模型，0 条通过输出契约，机械臂保持初始姿态。这里测到的是当前提示、接口和生成预算组合下的表现。没有动作进入执行，尚不能评价执行中打断或纠偏的效果。

[方案](../../../../../../docs/features/BASKET-RECOVER-01-P0-3.md) · [验收](TEST_PLAN.md) · [逐球数据](windows.csv) · [原始提示](seed1/l3/window1/prompt.txt) · [历史 P0-2 录像](../../../../no-policy/cases/BASKET-RECOVER-01/p0-2-intercept/seed1/compare.mp4)

|完整录像 1×|发出 / 接到 / 入篮|整轮得分|仿真 / 墙钟 s|按球序排列的首个失败原因|
|---|---|---|---|---|
|[Seed 1](seed1/review.mp4) · [判分](seed1/result.json)|3 / 0 / 0|0|27.25 / 27.22|对象行、截断、截断|
|[Seed 2](seed2/review.mp4) · [判分](seed2/result.json)|3 / 0 / 0|0|26.95 / 26.92|截断、负时间、多包一层对象|
|[Seed 3](seed3/review.mp4) · [判分](seed3/result.json)|3 / 0 / 0|0|26.65 / 26.61|负时间、对象行、截断|

三轮均漏掉前三球后提前结束，R1–R4 各 0/3，平均 0 分，无成功轮耗时。录像显示最终得分，全程无得分事件。绿点表示实测关节反解的手部原点，橙色是事后投影，未执行。截断时不拼接缺失路点。[P0-2 专用轨迹预测 A](../../../../no-policy/cases/BASKET-RECOVER-01/p0-2-intercept/README.md) 曾接住 11/13，前三球合计入篮 6/9，整轮成功 3/3。两套感知和规划不同，仅供参照。

![Seed 1 第一球的未执行提案](seed1/preview.jpg)

## 为什么失败

|在线拒绝原因|次数|证据|
|---|---:|---|
|生成达到上限|4/9|[样例](seed1/l3/window2/model.json) 用带字段名的对象逐点输出。四条都耗尽 512 token，未得到完整序列。|
|返回结构不符|3/9|两条用对象代替九列数组，一条包在 [waypoints](seed2/l3/window3/model.json) 内。即使语义可读，基线也不改写。|
|时间原点错误|2/9|[Seed 3 第一球](seed3/l3/window1/model.json) 和 Seed 2 第二球从 −1000 ms 开始。要求以最后一帧为零，所有路点都应在未来。|

放弃 0/9。5 条写完的提案分别有 7、7、7、8、7 个点，均有闭合，Seed 2 第三球缺释放。正式 IK、可行率、首点余量、下发、执行误差与实际闭合时延没有样本。

**如果只修复结构并把推理等待降到零，能接到吗？** 事后按字段名读取三条完整对象输出，不改动数值。Seed 1 第一球违反桌面净空，Seed 2 第三球和 Seed 3 第二球在当前 IK 求解器下无解。另外两条时间非法，即使零等待，首点仍然过期。求解器失败不能证明全局不可达。

|离线诊断|计划闭合时刻|夹持中心到球心|
|---|---:|---:|
|Seed 1 球 1|7.00 s|667.9 mm|
|Seed 2 球 2|14.95 s|484.7 mm|
|Seed 2 球 3|26.95 s|回合末无有效球位|
|Seed 3 球 1|4.50 s|223.3 mm|
|Seed 3 球 2|16.25 s|503.8 mm|

计算取手部原点沿局部 +Z 偏移 100 mm，比较首次要求闭合时最近的官方球心，时间差上限 26 ms。只估计计划误差。以 [Seed 1 第一球](seed1/l3/window1/model.json) 为例，手部目标高度 840 mm，手指向下，指尖约 727 mm，已低于 800 mm 桌面。设定闭合在输入后 3 s，此时球已滚过目标。Seed 3 第一球原定 4.50 s 闭合，回包后读到 4.65 s，已错过 150 ms。

**下一轮建议**　先把同一组输入用于离线对照，分开测约束数组生成和 token 预算对完整率的影响，再测有效轨迹的可达率、闭合误差和剩余时间。维持无答案提示，避免把格式改善误算成接球提升。改变策略前另行评审。

## 时延与资源

|9 次请求，线性分位数|P50|P95|
|---|---:|---:|
|构图、保存及请求准备|60.01 ms|69.63 ms|
|HTTP 发出至首个非空内容|152.52 ms|162.79 ms|
|HTTP 发出至流结束，含截断|664.90 ms|717.69 ms|
|输出 token|475|512|
|最新帧至回包后状态采样，仿真时钟|800 ms|880 ms|

首 token 已包含在请求耗时内。最后一行包括采样、准备、推理和回读，不与墙钟项相加。峰值整卡用量 27083 MiB（1 Hz 采样），客户端峰值 RSS 170276 KiB。每轮 resource.cpu 依次记录墙钟秒、用户秒、内核秒和峰值 RSS，resource.gpu 为整卡采样。

## 验收与复现

- 5090，RUABench e1cbd51，BASKET-RECOVER-01 实时 1×。NInfer 使用 neroued/Qwen4-35B-A3B-NInfer 的 qwen4_35b_a3b.ninfer，仓库元数据版本 c2c71ee14785204f649d88cf44e292bbbc1ed898（NVFP4 / FP8 标签），dflash2、7 draft tokens、18784 端口。温度 0、关闭思考、512 token。三轮共用驻留服务。未单独校验权重文件哈希。
- Seed 0 初版允许主动返回空数组，三次均放弃。正式提示要求尽力估计，解析器仍接受空数组。测试台在 4、14、24、34、44 s 触发，终局即停。三帧 RGB 及标定、本体进入模型。无目标坐标、候选、重试、轨迹修复或实时更新。执行器按 20 Hz 插值，预留两拍做预检，每批最多两点。仿真约束见 [l3_motion.py](../../../../../../agent/runtime/l3_motion.py)，桌面和自碰为近似检查。
- A01 位置 / 姿态最大误差 0.00027 mm / 0.0416° 以内。[A02](validation/calibration.json) 改用仅返回本体的回执后 23/23 点执行，12 批无累计漂移，停稳误差 0.034 mm、0.008° 以内。闭合目标 0.90 s，1.25 s 间距 0.363 mm，释放目标 1.30 s，1.80 s 恢复至 79.993 mm。[开度](validation/gap_mm.json)
- A03–A05 用 [checks.py](checks.py) 和 [verify.py](verify.py) 验证非法输入、超时、回合隔离、轨迹差异与冻结批次换图。A06 [Seed 0](validation/seed0/l3/window1/model.json) 用正式提示联调。模型未通过运动校验，实际运动精度仅由标定验证。完整录像分别 547、541、535 帧，已解码检查。
- 在已部署 5090 的 ruabench 根目录，将仓库中的 l3_client.py、l3_motion.py、l3_qwen.py、env/ruabench/observation 下的 observer.py 与 serve_joint.py、本目录 Python 和 shell 脚本平铺到 ball03。保留已有 env.sh、obs01/v2 和 src。下面使用空的运行目录，避免覆盖既有结果。标定与联调独立于正式种子。

```bash
export PYTHONPATH=$PWD/ball03:$PWD/obs01/v2:$PWD/src:$PWD/src/policy/agent/rpent
PY=src/.venv-isaac/bin/python
CALIBRATE=1 PREFIX=probe4 bash ball03/run.sh A0
$PY ball03/checks.py runs/probe4-A0/l3 | tee ball03/tests.log
PREFIX=probe5 OBS_PORT=18973 bash ball03/run.sh A0
bash ball03/matrix.sh | tee ball03/matrix.log
$PY ball03/analyze.py
OUT=/tmp $PY ball03/verify.py
for i in 1 2 3; do $PY ball03/render.py "$i"; done
```

[冻结文件哈希](frozen.sha) · [正式日志](matrix.txt) · [归档校验](SHA256SUMS)。原始 review.mp4、仿真日志及 trace 保存在 5090 的 /home/ubuntu/zhangxiaoan/ruabench/runs/l3v3-A{1,2,3}。
