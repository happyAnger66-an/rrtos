# 5090 · CUA-Speedrun 0.3.14 / OSWorld-50

所有命令从 /home/ubuntu/zhangxiaoan/cua-speedrun 运行。登录后先执行 source env.sh。

- ./status.sh 查看下载及运行日志摘要。cua-speedrun doctor 检查本机能力，忽略未配置的 Modal。
- 模型由 get_model.py 从 ModelScope Qwen/Qwen3-VL-8B-Instruct-FP8 下载并逐文件校验。推理独立使用 .infer，评测使用 .venv。
- 镜像由 parallel.py 从 ModelScope xlangai/ubuntu_osworld 分段下载，重跑会读取 data/Ubuntu.qcow2.progress。原始压缩包需保留在 data。具备 KVM、qemu-system-x86、qemu-utils、libguestfs-tools 后运行 ./prepare.sh，由上游脚本核对 SHA256，创建定制磁盘。
- 模型启动前检查显存和端口。运行 ./serve.sh，仅监听 127.0.0.1:18091。在另一终端 source env.sh 后执行 python agent/init.py && python test_model.py 验证截图定位。
- ./run.sh smoke 单独运行修改虚拟机时区的任务，最多 12 步。./run.sh osworld-50 全量串行评测，每个任务最多 100 步。查看 data/runs 和 cua-speedrun evaluations。
- Agent 基于内置 qwen3vl 改造，init.py 仅检查本机端点。--no-gpu 限制的是评测客户端，模型服务单独使用 GPU。服务端使用本地模型文件，未启用 Modal。OSWorld 部分任务会从外网下载素材。
- 当前为逐截图调用的基准，未实现全双工观测和动态注入。

## 本机验证
- ./start.sh 后台启动模型，查看 logs/serve 和 logs/server.pid。curl -fsS http://127.0.0.1:18091/health 检查就绪。已启动时直接复用。停止请运行 ./stop.sh。
- 0.3.14 原始 hook 使用 osworld_server.service，此固定镜像实际是 osworld.service。subset.py 只修正本地评测副本启动服务名、名称和版本。请使用 ./run.sh 的目录参数，不要直接使用内置名称。
- 第 1 次评测因服务名错误取消。第 2 次评测 svc_2_096998 运行完毕，时区任务得分 0。cua-speedrun status 2 或 data/runs/svc_2_096998 查看结果。agent.stderr 记录模型返回和点击坐标，frame_*.png 是输入图，episode 下是轨迹和评分。
- 启动脚本使用本机回环地址，未配置开机启动。网络代理和 Hugging Face 任务素材未配置，不能据此推断全部任务可用。
