---
name: deploy-ninfer-qwen4-5090
description: 在 RTX 5090 上用 Docker 编译和部署 NInfer Qwen4-35B-A3B，校验多模态接口、显存和延迟，复现 RRTOS 的 RUABench Panda 5 号包裹离线或实时评测。适用于部署、升级、重启、排障或复测该后端。
---

# NInfer · Qwen4-35B-A3B · RTX 5090

默认 SSH 别名为 `gpu5090`，远端目录为 `/home/ubuntu/zhangxiaoan/ninfer`。从仓库的本 Skill 目录执行同步命令。权重和构建依赖都在 GPU 主机直接下载。不要把模型文件同步进仓库。

## 先判断运行状态

```bash
ssh gpu5090 'nvidia-smi; free -h; df -h /home/ubuntu; docker ps -a --filter name=rrtos-ninfer-qwen4; curl -fsS --max-time 3 http://127.0.0.1:18784/v1/models'
```

已有同名健康服务时直接做验证。新建环境需有 Docker GPU 权限、可访问内网镜像及 Hugging Face、有充足的主机内存和至少 100 GiB 可用磁盘（下载合并时保留两份数据）。显存冲突时先查明进程来源，不停其他服务。只使用专属目录，先对照已有脚本避免覆盖他人修改。

```bash
ssh gpu5090 'mkdir -p /home/ubuntu/zhangxiaoan/ninfer'
scp scripts/* gpu5090:/home/ubuntu/zhangxiaoan/ninfer/
ssh gpu5090
cd /home/ubuntu/zhangxiaoan/ninfer
```

## 构建和启动

在远端同一目录执行。先读 [部署记录](references/run.md) 检查 DNS 和下载条件。新部署时，权重和源码可并行下载。若长连接中断，检查现有进程与日志，避免同时运行多个下载器。分片按已落盘的字节断点续传，合并后校验 SHA-256。

```bash
set -e
python3 download.py >progress.log 2>&1 & download_pid=$!
bash source.sh
bash build.sh >build.log 2>&1
wait "$download_pid"
tail progress.log build.log
bash serve.sh start
bash serve.sh logs
python3 smoke.py
python3 replay.py >replay.jsonl
```

确认 `/v1/models` 返回 qwen4-35b-a3b。smoke.py 先检查文本，再识别既有评测裁剪图中的数字 5。也可传入另一张标明 5 的 PNG。重复同图延迟可能命中缓存，单独记录实际抓取的 HTTP 延迟。排障查看 [部署记录](references/run.md)。

## 验证仿真

沿用相邻 `../ruabench` 的 env.sh、官方场景、src/.venv-isaac 和 qagent/grasp.py。若缺少策略文件，从仓库 agent/ruabench/grasp.py 同步。case.sh 在本次输出目录旁的 .agent 目录生成策略副本，修改服务入口、模型名和思考开关。离线与实时分别执行，避免同时争用仿真资源。

```bash
bash case.sh offline
bash case.sh realtime
```

按输出路径查看 env_0/result.json、decisions.jsonl、review.mp4。分别报告 valid、得分、拦截和入篮状态、HTTP 调用数与中位数。该策略由模型读图选择 WAIT 或 PICK，轨迹由本地 IK 生成。单个 seed 无法衡量成功率。

服务默认只监听回环地址。用户要求保留部署时维持在线。仅在需要停止本部署时运行 `bash serve.sh stop`，保留宿主机上的权重和编译缓存。

## 多 seed 实时评测

用 `bash case.sh realtime 3` 跑指定 seed，或用 `bash series.sh 1 2 3 4 5` 串行评测多个 seed。远端 case.sh 需支持第二个参数。多 seed 会改变目标编号、包裹外形和标签朝向，报告任务成功率时保留每轮实际指令。统计以有效回合为分母，延迟对所有实际模型 HTTP 请求合并取线性插值分位数。策略检查可能不触发模型或触发多次。

analyze.py 仅用于回合结束后的复盘，在相同版本的 RUABench src 下用 .venv-isaac 和 PYTHONPATH=$PWD 执行，参数为绝对路径的回合目录。先匹配目标编号、接收篮位置和包裹数量。观察时刻按 Y 坐标近邻推定候选身份，多个包裹贴近时须核对视频。clip.py 使用结果与视频帧时间戳生成 clip.mp4，侧边栏按采样时刻展示，同一时刻优先显示目标候选，完整请求见 decisions.jsonl。目标位置仅来自离线分析，不加入策略输入。

合成视频用 `python concat.py <汇总目录> <回合目录...>`，汇总目录须已存在。全部测试结束后，可执行 `python probe.py <回合目录...>` 在同一服务重放原图，对照完整提示和只读数字提示。重放请求不能混入正式延迟统计。
