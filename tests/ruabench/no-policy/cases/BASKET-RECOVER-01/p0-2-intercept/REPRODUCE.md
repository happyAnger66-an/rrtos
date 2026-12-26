# P0-2 复现与验收

[评审用例](TEST_PLAN.md) · [开发方案](../../../../../../docs/features/BASKET-RECOVER-01-P0-2.md) · [实验结论](README.md)

## 环境与运行

RTX 5090，Ubuntu 22.04，RUABench e1cbd51，沿用 P0-1 的 Isaac、资产和 RPent v2。官方实时模式 1×、单 Panda，外部 RGB-D，独立观测 15 Hz、关节状态 20 Hz。NInfer 服务驻留，未调用模型。只写单段 joint_abs，每段 2 点，闭合前可缩为 1 点。实际段间可能等待，停留由环境处理。

部署到独立工作副本。以 5090 的 /home/ubuntu/zhangxiaoan/ruabench 为根，预先配置 env.sh、src/.venv-isaac、obs01/v2。创建 ball02 子目录，复制以下文件到该目录。

- 仓库 agent/ruabench/intercept/*.py 和 agent/ruabench/grasp.py
- env/ruabench/observation/{serve_joint,observer}.py
- 本目录全部 .py 和 .sh

从工作副本根目录执行。各轮输出目录必须不存在。实际采集的标定批次为 cal3-D0。下列命令采用独立前缀。

```bash
P=src/.venv-isaac/bin/python
export PYTHONPATH=$PWD/ball02:$PWD/obs01/v2:$PWD/src:$PWD/src/policy/agent/rpent
export OUT=$PWD/ball02
PREFIX=cal bash ball02/run.sh D0 >ball02/depth.log 2>&1
$P ball02/calibrate.py runs/cal-D0 ball02/depth.log
$P ball02/checks.py
$P ball02/writer_checks.py
PREFIX=trial bash ball02/run.sh A0
TEST_SHIFT=1 PREFIX=shift bash ball02/run.sh C0 B0
bash ball02/matrix.sh
```

matrix.sh 顺序为 A1/B1/C1、B2/C2/A2、C3/A3/B3，强制关闭注入。只允许初始化失败且无客户端记录时另起目录重试。若尝试号有变，按日志替换下列 paired1。严禁按成绩挑选回合。

```bash
$P ball02/extract.py paired1-{A1,B1,C1,B2,C2,A2,C3,A3,B3}
$P ball02/report.py ball02/results >ball02/results/summary.json
$P ball02/shots.py ball02/results >ball02/results/shots.csv
$P ball02/render.py 1 2 3
```

已归档的结果不需要 GPU。可在本目录直接核验。

```bash
shasum -a 256 -c SHA256SUMS
python3 report.py . | diff -u summary.json -
python3 shots.py . | diff -u shots.csv -
```

## 核对方法

- 评分只读各组 result.json。evidence.json.gz 保存相机年龄、目标估计、下发时间、环境接受及完成、真实关节和物体状态、官方进度及资源统计。物体真值仅在 extract、calibrate 和事后分析中使用。
- 帧时间由仿真时钟给出，分辨率 50 ms，同一时刻不代表 RPC 耗时为零。gap_ms 为相邻两段前一段完成至后一段接受。age_ms 是回包里的状态时间减采集时间，不含到客户端的传输延迟。GPU 为设备级 1 Hz 采样，含常驻服务，CPU 为客户端进程。报告 P50 与最近秩 P95，预测标定使用 NumPy 插值分位数。
- [逐球明细](shots.csv) 按官方发球周期分段，vy 从发球后 1 到 1.5 秒的状态差分得到。单球是否入篮按 recovered_ids。官方输出只给 caught_count 合计，不能用夹爪间距反推每一颗的官方抓取判定。
- 录像横向按仿真时间同步，官方外部录像以 20 fps 回放。绿线显示最近 550 ms 的轨迹估计，橙圈为预计截点。状态标签根据日志近似划分，底栏是最终成绩。早停侧定格。录像显示的是仿真相机，客户端另按 15 Hz 读取。
- TC04 的 [受控改轨录像](seed0/C/switch.mp4) 专门回看已记录的 Seed 0 第二球。diagnostic.py 只用于该条固定证据，使用实际关节正运动学和已知基座 Y=0 复核。偏移只加在预测输入，未让仿真球实际转弯。正式分数不含 Seed 0。

## 实现边界

在线只用外部深度拟合球心和桌面附近的运动，按最近 3–6 帧拟合速度、补偿滚动减速。依赖固定机位、球半径约 18 mm、已知桌高和篮子大致区域。建轨要求正向速度在 0.17–0.45 m/s。用视觉线程更新最新预测，单写线程在边界解逆运动学，版本只在本地生效。没有独立规划线程或已提交段的底层撤回。C 从命令轨迹插值，使用关节反馈做有限补偿。失联超过 200 ms 进入暂停。抓取后按两次夹爪间距判断搬运，未做腕部视觉随手复核。工作区和关节限制无法代替完整避障。仅用于此仿真任务。

首轮标定曾因 VLAAdapter 未提供相机参数而失败，后改到读端取标定，另一次碰到旧服务端口，改用独立端口。Seed 0 初版受控注入只在追踪阶段生效，B 重试时偏移会消失，因此最初 B 的重复触发不适合与 C 比较。修订只扩展测试注入的持续范围。正式 9 轮使用同一冻结版本且禁用注入。归档哈希指向实际运行版本，仓库版另外做了排版和测试分支修订。
