# 私有实时多模态推理系统
面向仿真与机器人 · 架构决策与验证计划 · v0.1

**建议先跑两条独立基线。** 用 MOSS-VL Realtime 验证持续会话和动态视觉输入，用 openpi + LIBERO 验证动作闭环。共享观测编号、控制权、时间轴和回放记录。之后才允许前者从白名单中提出子任务。首版保持同会话的 Prefill 与 Decode 同卡或同一 TP 组，将跨节点 P/D 作为可切换实验。

目标是验证 [Skydive 公开的连续感知与实时干预行为](https://openai.com/index/meet-skydive/)。OpenAI 没有公开其完整服务端，本文不假设其 KV 调度细节。以下方案按私有局域网、NVIDIA GPU、机械臂操作任务、可获取匹配策略权重设计。仿真先用 LIBERO。移动底盘、人形或其他真机需要替换策略和控制契约。

## 01　开源选型与证据

| 优先级 | 项目 | 能复用的部分 | 需要自行验证或补齐 |
|---|---|---|---|
| 主线 A | [MOSS-VL](https://github.com/OpenMOSS/MOSS-VL/blob/main/inference/realtime/README.md) 与 [SGLang-Omni-Realtime](https://github.com/fnlp-vision/sglang-omni-realtime) | 带时间戳的逐帧输入、增量视觉特征与 KV、提示打断、静默、按会话调度、视觉滑窗 | 专用 fork 和配套权重。输出为文本或静默，需要任务评估和技能映射，不能直接控制关节 |
| 主线 B | [openpi LIBERO](https://github.com/Physical-Intelligence/openpi/tree/main/examples/libero) | 仿真、策略服务、观测映射、动作块、任务成功信号 | 原示例按块同步请求。需补异步采集、独立推理 worker、动作过期与抢控 |
| 远程控制参考 | [LeRobot Remote Inference](https://github.com/huggingface/lerobot/blob/main/docs/source/remote_inference.mdx) 与 [realtime-vla-v2](https://github.com/dexmal/realtime-vla-v2) | 对齐动作时间、处理推理期间已执行的轨迹、传感器与执行日志 | 可在全 LeRobot 栈中直接评估其 Zenoh 方案。已有 openpi 链路先复用时序设计，避免引入两个动作队列 |
| 原生音视频备选 | [vLLM-Omni MiniCPM-o 4.5](https://github.com/vllm-project/vllm-omni/blob/main/examples/online_serving/minicpmo/README.md) | Thinker-only 模式收音视频、输出文本，支持全双工会话 | [能力协商](https://github.com/vllm-project/vllm-omni/blob/main/docs/serving/full_duplex_api.md)逐项检查。示例音频按秒分组，堆叠帧不等于缩短决策周期 |
| 分离基线 | [vLLM E 分离](https://docs.vllm.ai/en/stable/features/disagg_encoder/) 与 [P/D 分离](https://docs.vllm.ai/en/v0.35.0/features/disagg_prefill/) | 先用 Qwen2.5-VL 跑 EC 传输，再验证 NIXL 或 Mooncake KV 传输 | 属于独立对照组。没有证据表明上述插件可直接接管 MOSS 持久会话 |
| 优化研究 | [StreamingVLA](https://github.com/gen-robot/StreamingVLA)、[Reflex](https://github.com/9yc/Reflex)、[StreamingVLM](https://github.com/mit-han-lab/streaming-vlm) | 分别研究动作与观测重叠、流匹配在线执行、紧凑视觉 KV | 需要对应模型假设或专用 checkpoint。先保留原始策略作为正确性基线 |
| 桌面交互参考 | [MiniSkydive](https://github.com/MiG-NJU/MiniSkydive)、[OpenSkydive](https://github.com/approximatelabs/OpenSkydive) | 前者适合参考界面与快慢路径，后者展示短周期动作预测 | 桌面键鼠动作空间与机器人不同。私有环境关闭外部模型调用，GUI 只用于隔离演示 |

**选型依据。** MOSS [专用协议与调度说明](https://github.com/fnlp-vision/sglang-omni-realtime/blob/main/docs/cookbook/moss_vl_realtime.md)明确描述持久请求、帧与提示 extend、输入背压及 prompt 在安全 Token 边界的追加。主线最先验证这套代码。记录实际仓库 SHA、模型 revision、许可证、镜像 digest、GPU 与驱动。main 分支说明和本地检出可能不同。

## 02　部署拓扑与边界

```text
设备观测 + 人工指令 → 双工网关 → 会话调度与观测对齐
                                ├→ VLM 持久会话 → 候选目标 → 目标审核
                                └→ VLA 策略 ← 最新已批准目标
本地控制器 ← 动作校验与缓冲 ← 动作块 ┘
   └─ 回执 / 新观测 / 接管 → 网关
```

- **设备/仿真端**同时采集相机、关节或末端状态、用户指令。多相机按时间对齐成一组。快照按 obs_id 保留可追溯记录，不能把最新腕部图和上一时刻的本体状态任意拼接。控制周期由本地驱动或模拟器决定。
- **私有网关**提供稳定的双向接口、设备身份、单写者租约和流量控制。先用独立 gRPC 流传 JPEG 与状态。大流量时控制与媒体分连接，避免视频占满同一 TCP 通道。需要浏览器、音频或广域网时再加 WebRTC，保持帧编号和时间戳。视频压缩对任务准确率的影响要单测。
- **Session Runtime**维护任务目标、epoch、最新执行进度、模型版本和 worker 归属。初版单进程 actor 即可，持久化事件日志，不把 KV 张量写入 Redis。多实例阶段才引入带 fencing token 的租约和路由表。
- **视觉语言模型慢路径**持续观察和接受改口，输出候选子任务或解释。首轮只记录。若允许改目标，受限解析器检查技能、参数、场景和有效期，再交给本地授权。语音先用内网流式 ASR 产生文本事件，另做原生双工 A/B。语音停机不可替代现场急停。
- **VLA 快路径**使用已认可的当前目标、相机和本体状态预测动作块。每块无需等待 VLM 回复。若云端抖动无法满足时限，可把策略下沉到机器人，保留云端语义会话。两条路径各自拥有模型和状态，只共享观测引用与版本化目标。
- **本地执行器**拥有最终执行权。它按本地 tick 从队列取动作，检查时效、控制模式、校准、工作空间及驱动状态。云端不承担硬实时伺服。故障由本地独立控制器按设备设计进入安全状态。

## 03　双工、会话与 KV 究竟如何衔接

双工分三个可测层次。连接可以边收边发；应用可以在 GPU 忙时接收新观测；推理引擎能把新观测提交到同一个活跃上下文，影响后续生成。前两项通过也不能证明第三项。

### 一次观测的生命周期

1. 网关给每个设备绑定 session_id 与 epoch。传感器产生 obs_id，和采集时间、相机集、状态时间一起记录。记录媒体到达、排队、编码和模型提交各自的时间。
2. 向 MOSS 的 /v1/video/realtime 配置会话，等 session.ready。依次发送 input.frame 元数据、等 ready、发二进制、等 accepted 和 processed。帧与文本共用递增 seq_no。保留 obs_id 与 seq_no 的映射。accepted 只表示收到了输入。
3. 参考实现可在安全迭代边界吸收帧特征，做增量前向，再根据更新后的上下文采样。正在执行的 CUDA 工作允许完成，但旧版本结果不可下发。只有把 processed 与后端 trace 对齐后才能标记 KV 已提交。纯 VLA 仅标记 CONSUMED。
4. 普通帧与改口分开。不要给每张图片重复附带任务 prompt，它会改变 turn。新提示会触发 response.turn.interrupted，原生 response.done 结束持久会话。普通帧即使被处理也可能只得到静默。
5. 在推理调度器为输出绑定生成时的观测水位、turn 和 epoch。若上游未暴露此信息，先在 worker 增加 trace，不能用收到回复时的最新帧来猜。缺少可靠关联时只能回放或影子观察。

### 缓存与重建

| 状态 | 所有者 | 更新与失效 |
|---|---|---|
| 任务记录、已执行动作、用户目标 | Session Runtime + 设备回执 | 跨模型进程保存。故障时先向设备核对最后已执行步骤 |
| 视觉特征 | 编码 worker | 依赖模型版本、预处理、相机和帧内容。应保留视觉位置和时间元数据 |
| VLM 各层 KV | 会话所属推理 worker | 复用有效因果前缀，视觉 embedding 仍需增量前向。改写已有前缀时重算受影响后缀 |
| π0.5 前缀 KV | 单次策略调用 | 复用于当前动作块的去噪步骤。观测变化后按模型逻辑重建，不能跨帧盲目拼接 |
| 未执行动作段 | 本地控制端 | 按 tick 与 epoch 淘汰。禁止将旧策略输出作为新任务动作重放 |

MOSS 启动脚本默认 4 个会话、131072 上下文、60 秒视觉 KV 窗口，属于配置默认值。静默会话仍占用资源，KV 紧张时后端可能中止最重会话。用会话上限和 KV 水位提前拒绝新连接，先测 1 路再递增。断连恢复靠任务摘要、最新观测和动作回执重建新会话。恢复文本历史不会恢复原 GPU KV。

**工作区源码核对。** 下列路径相对 r-infra，均只读检查。

- SGLang 17f7565022，inference/sglang/python/sglang/srt/session/session_controller.py 的 streaming 分支拒绝同会话第二个在途 turn。streaming_session.py 的 SessionSlot 管理跨 turn KV。这与 MOSS 专用 fork 的实时单请求调度不同。
- vLLM 6a1ff7bdb7，inference/vllm/vllm/v1/core/sched/scheduler.py 的 add_request、_handle_stopped_request、_update_request_as_session 展示先排队再在停止边界应用 update 的路径。末尾采样 Token 有单独处理。若用固定长度切块，要核对最后一个有效动作 Token 是否丢失。
- openpi 1553b94，openpi/src/openpi/models_pytorch/pi0_pytorch.py 的 sample_actions 先构建图文前缀，再在去噪循环复用。openpi/src/openpi/serving/websocket_policy_server.py 的接收、infer、发送在同一循环。单换为 WebSocket 仍需移出阻塞推理。
- openpi/examples/libero/main.py 默认 replan_steps=5。先保持原始图像变换、腕部视角、状态、提示和动作转换，逐项替换传输。lingbot-vla-v2/deploy/websocket_policy_server.py 也可按同一方式适配。FlashRT/serving/robot_host 是骨架，robot_handoff 是机制示例，尚不能当作已验证的真机控制栈。

## 04　E / P / D 分离的实验路线

E 生成视觉特征，P 处理一段新增输入，D 自回归生成。P 和 D 都要访问当前有效历史。优先测单会话响应，再测干扰下的并发吞吐。

| 方案 | 数据移动 | 想验证的问题 |
|---|---|---|
| A 同置 EPD | 同一实例持有 KV | 建立正确性、低并发延迟和显存基准 |
| B 独立 E + 同置 PD | 只传特征、网格、模态位置信息 | 视觉编码是否阻塞 Decode，节省的排队能否覆盖传输 |
| C 首轮 P 分离 + D 本地追加 | 初始 KV 迁移一次，后续 D 做小块 extend | 长首轮与高频短帧共存时，分离首轮是否改善尾延迟 |
| D 完整 E / P / D | 每轮保持一致的前缀，传输新增 KV 或在 P 端重算缺失后缀 | 高并发下的收益能否覆盖同步成本。这是自研实验项 |

**全分离的关键。** 假设 P 保留了第一帧的 356 个位置，D 又实际计算了 5 个动作位置。新帧到达后，P 需要补齐 5 个位置的 KV 或取得对应 Token 重算，再处理新帧。D 已采样但尚未进入前向的 Token 需单独记账。每次交接核对模型、位置编码、缓存格式、有效前缀摘要、已物化长度和版本。页传输完成后才切换写入权，超时回退本地或重建，禁止两边各自追加并直接拼接。

**量级示例。** 对普通全注意力 GQA，单 Token KV 字节为 2 × 层数 × KV 头数 × head_dim × 元素字节。假设 32 层、8 个 KV 头、128 维、BF16，256 个新位置约 32 MiB。若传的是 256 × 4096 的 BF16 特征，仅 2 MiB。在 25 Gbit/s 链路，单向串行化下界约 10.7 ms 与 0.67 ms。没有计入排队、跨卡同步、分片、协议及反向差量。实际模型以实测为准。

**现有实验入口。** 在 inference/vllm/examples/disaggregated/disaggregated_encoder/ 核对 README 与环境后，分别运行 disagg_1e1pd_example.sh 和 disagg_1e1p1d_example.sh。前者按默认配置使用两个 GPU 角色，后者三个。先用相同 Qwen2.5-VL 权重和固定图片核对结果，再加入多轮回放。不要把通用图片请求的分离结果当成 MOSS 热会话已支持跨节点。

## 05　仿真与真机共用 API

[下载 realtime.proto](realtime.proto) 是自定义网关协议草案。Control 与 PushObservations 是两个独立双向 RPC。上游 WebSocket 由适配器桥接。生产环境需实现双向认证、凭据与 device_id 绑定、配额、媒体大小上限和每次会话唯一写入权。内网离线部署使用镜像与权重白名单，审核自定义模型代码并禁止运行时公网回退。

1. **协商**　客户端 Control.Open 指定 REPLAY、SIM、SHADOW 或 SUPERVISED，携带设备、策略、时钟域、tick 周期和 profile 摘要。双方校验相机标定、状态与动作维数、关节顺序、单位、坐标系、归一化、绝对或增量语义。Ready 返回初始 epoch、模型 revision 和可用输入额度。Open 不激活执行器。
2. **观测**　每个包消耗一个额度，终态回执归还一次。普通观测只保留最新未发送的完整相机组，关键事件单独排队。队列饱和先限流，再显式报错。控制与反馈走独立通道。若指定 base_obs_id 尚未到达，短时等待或拒绝，不静默替换观测。
3. **决策**　Goal 只代表候选技能，设备通过 GoalDecision 确认或拒绝当前版本中未过期的提案。已批准目标由受信策略适配器映射到训练时提示。Chunk 携带 action_id、目标、原始 obs_id、采集时间、起始 tick、有效期和动作序列。控制端根据本地记录复核元数据，检查形状、有限值、动作边界和连续性。无 profile、未知会话、缺失观测或不匹配目标全部拒绝。
4. **执行**　每个 tick 再检查 epoch、动作年龄和租约。迟到的绝对时序轨迹只有在经验证可跳过前缀时才对齐；相对位移或依赖完整前缀的动作块迟到时整块拒绝并重算。按 session、epoch、action_id 去重，记录实际执行数量。ACK 丢失时先对账，不能盲重发。
5. **打断**　端侧先撤销执行许可、递增 epoch，清空未执行段并上报 Invalidate。服务端确认新版本，丢弃旧推理结果并重设目标。协议中的 invalidated_epoch 指被废弃的旧值，外层 session.epoch 为新值。断线时停止续租，按机型定义的本地安全行为处理。重连必须重新确认控制权。
6. **时间与回放**　观测和动作年龄用同一设备的单调时钟计算。仿真 tick 和真实耗时分别记录。云端用本地时钟测各阶段耗时，禁止直接相减两台机器的单调时间。日志默认只留摘要、序号与耗时，受控回放集单独管理。

### 可复核的用例

| 输入与故障 | 期望与证据 |
|---|---|
| A 帧显示左方目标，生成过程中 B 帧将目标移到右方 | 对照 A-only、A+B 两次回放。记录 request id、旧 KV 命中、B 提交位置、后续首个受影响输出。只收到 B 的 ACK 不算成功 |
| 旧 epoch 7 的动作在接管切到 8 后到达 | 返回 REJECTED，实际执行数 0。连续重复 100 次并查询执行端日志 |
| 已执行 2/5 步时断线，随后重复同一 action_id | 记录 PARTIAL 和最后 tick，不重放已执行段。无新授权时保持不可执行 |
| GPU 推理堆积、图像丢包、关键帧乱序、摄像头失联 | 内存有界，控制链路可用，过期动作不下发。关键观测不完整时暂停自动执行 |
| 视觉窗口滚动、会话闲置、worker 重启、KV 耗尽 | 记录淘汰、重建与恢复耗时。新会话不继承旧动作许可，跨会话数据串扰为零 |
| 相同权重和输入，整段重算对照增量或分离 | 固定位置、时间、采样参数和视觉窗口，在相同有效上下文内比较 logits 误差与任务行为。浮点阈值先用重复运行建立 |

## 06　如何启动第一轮验证

**资源按实验拓扑估算。** 只有一张可用 GPU 时分时运行两条基线；两张足够装载对应模型的 GPU 时，建议分别放 VLM 与 VLA，先隔离资源竞争。另行复用两卡做 E + PD，三卡做 E/P/D。模型显存要按权重、KV 池、图捕获、视觉峰值和并发实测。单卡放不下时先缩短窗口、降低并发或按后端能力使用 TP。CPU 可先做消息回放与故障注入。

### 阶段 A　两条基线分开跑

**A1　流式 VLM。** 按[项目安装说明](https://github.com/fnlp-vision/sglang-omni-realtime)建立独立 Python 3.12 环境，准备 OpenMOSS-Team/MOSS-VL-Realtime-SGLANG 的本地快照。在该项目根目录运行下列上游入口。自带样例末帧带 final，只验证有限回放。持续相机接入要用自定义适配器，保持流打开，结束时再发 final。先按 1 FPS 验证语义，再扫 2/5/10 FPS；这些是负载测试点。

```bash
source .venv/bin/activate
export MODEL_PATH="$HOME/models/MOSS-VL-Realtime-SGLANG"
export CUDA_HOME="$(python deployment/repro/cuda_toolkit.py)"
export CUDA_PATH="$CUDA_HOME"
export PATH="$CUDA_HOME/bin:$PATH"
python deployment/moss_vl_realtime/check_env.py "$MODEL_PATH"
bash deployment/moss_vl_realtime/start.sh "$MODEL_PATH"
```

```bash
# 另一终端，同一项目和环境
curl --fail http://127.0.0.1:18500/health
python examples/moss_vl_realtime_client.py \
  --url ws://127.0.0.1:18500/v1/video/realtime \
  --prompt "Describe relevant changes." \
  --frame deployment/moss_vl_realtime/cases/cd067_sbpro_L2_stream_000122/frame_0000.png --timestamp 0.0 \
  --frame deployment/moss_vl_realtime/cases/cd067_sbpro_L2_stream_000122/frame_0001.png --timestamp 1.0
```

**A2　机器人。** 在已有 openpi 仓库按 examples/libero/README.md 准备依赖、子模块、EGL、数据及匹配的 pi05_libero checkpoint。下方使用已审查的本地权重，执行前设置 PI05_LIBERO_DIR，分别使用策略端和仿真端的独立虚拟环境。示例服务默认监听所有网卡，仅在隔离网络使用，限制 8000 端口访问。上游 Compose 启用 privileged 和 host 网络，首轮建议用非容器示例。无外网时预缓存依赖。先保留原同步版本与固定种子集，记录 obs、动作块、成功率和计算时间。

```bash
cd openpi
uv run --offline scripts/serve_policy.py policy:checkpoint --policy.config pi05_libero \
  --policy.dir "${PI05_LIBERO_DIR:?set local checkpoint directory}"
# 另一终端，在 openpi 根目录
source examples/libero/.venv/bin/activate
export PYTHONPATH="$PWD/third_party/libero:${PYTHONPATH:-}"
MUJOCO_GL=egl python examples/libero/main.py --host 127.0.0.1
```

**注意仿真时钟。** 同步仿真在等策略时可能冻结。增加按真实时间推进的测试模式，并单独记录暂停时间，否则无法验证云端抖动。回放先用本地策略或空动作验证传输，再比较同一初态集的实际成功率。

### 阶段 B　自研最小闭环

1. 实现 proto 两个 RPC、模拟器客户端、记录器与确定性假策略。先跑重放、乱序、过期、撤权测试。
2. 封装 openpi 进程，独立收包与推理，限制每台设备的在途动作块。切换为有界执行队列。只有策略支持时才用 Real-Time Chunking，普通异步缓冲不能替代条件化重规划。
3. 接入 MOSS 旁路观察同一组画面。先统计白名单技能识别、无效指令、静默、改口成功率。通过后才测试同一仿真中的目标切换。LIBERO 单任务若不支持切换，另建可控双目标场景。
4. 对照按需截图、持续收帧但动作边界追加、活跃会话动态追加。最后再对比 E/PD 和完整 P/D。每组只改变一个因素，固定权重、分辨率、轨迹与采样。

### 阶段 C　验收与上线边界

以 1、2、4 路并发和 0、20、50、100 ms 附加往返延迟为起点。按 P50/P95/P99 报告采集到首次有效动作、输入提交到输出、动作执行时观测年龄、队列断粮比例、打断到本地停止、KV 高水位和任务成功率。分开报告推理服务时间与端到端时间。

举例：仿真设 20 Hz，剩余 4 个可执行动作时开始补充，只有 200 ms 缓冲。预留 50 ms 抖动余量后，建议先将补充链路 P99 目标定为 150 ms 以内。若旧动作已失效，缓冲时间立即归零。此例不构成真机时限或安全保证。以同一任务集的同步基线为参照，同时检查成功率和错误动作，不能只看 tokens/s。

真机先影子观察，动作发往空执行器。进入受监督试验前，由设备负责人按机型确认独立急停、失联与制动策略、受限空间、硬件联锁和本地权限。握持负载时直接断力可能危险。分级验证并保留现场接管。参考 [OSHA 机器人安全技术手册](https://www.osha.gov/otm/section-4-safety-hazards/chapter-4)及[ros2_control 控制器管理](https://control.ros.org/rolling/doc/ros2_control/controller_manager/doc/userdoc.html)，实际遵循设备手册与适用规范。

**本次交付范围。** 已做开源文档调研、本地关键源码核对和协议编译检查。未在目标 GPU 部署模型，未运行闭环或控制真机。开工前确定 GPU 型号与数量、节点互联、控制周期与最大可接受观测年龄、相机和动作 profile、已适配策略、是否需要原生语音及预期并发。
