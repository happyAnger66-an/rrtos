# P0-4 · PUMA 动态抓取与 Molmo2-8B 视觉定位

[已完成的 24 轮结果](../reports/P0-4-results.md) · [配对录像集锦](../reports/P0-4.mp4)

**用户已评审通过（PUMA 先用官方 DOMINO）** · [Molmo2 用例](../../tests/ruabench/molmo2-8b/cases/multi-task/p0-4/TEST_PLAN.md) · [PUMA 用例](../../tests/domino/puma/cases/multi-task/p0-4/TEST_PLAN.md) · [选型依据](../design/references/ultrafast-ruabench.html)

## 核心问题

同一模型在同一场景中，推理时物理继续推进会少完成几轮？分开评估两套系统。不得将不同机器人、任务或时钟定义的百分比横向排序。

|组|场景与种子|离线|实时|测量对象|
|---|---|---:|---:|---|
|M · RUABench 单臂 Panda|C-TR-02、C-TR-01，Seed 1/2/3|6|6|Molmo2-8B 定位 + 现有抓取、分拣技能|
|P · DOMINO 双臂 ALOHA|place_can_basket、place_object_basket，每项三条冻结场景|6|6|官方 PUMA 策略，实时为自研 1× 调度|
|合计|同组配对|12|12|首轮 24 个有效回合，调试不计分|

保持 [RUABench 五项固定表](../../tests/ruabench/regression.json)。M 的另外三项没有对应动作技能，列为未测，不能用 π0.5 代跑。P 原生专项在回归表外，五项标为机器人接口不适配。若要将 PUMA 迁移到 Panda，另评审动作头、视角与配对训练数据。原有 P0-3.3 组别保持不变。

## 评审时的预检状态与部署计划

- 5090 只读预检显示总显存 32607 MiB，当时可用 9336 MiB、磁盘可用 616 GiB，RUABench 为 e1cbd51。权重尚未下载，模型尚未运行。按既有 GPU 交接流程临停本项目 rrtos-ninfer-qwen4，分模型独立运行，退出和异常后恢复并检查接口。其他进程保持原状。
- 所有权重、仿真资产和依赖在 5090 的 /home/ubuntu/zhangxiaoan 目录中获取。先查 ModelScope 并验证文件清单、版本与校验和。[Molmo2](https://modelscope.cn/models/allenai/Molmo2-8B) 清单可读，8 个权重分片，共约 34.65 GB 文件。优先 BF16 加载，记录实际显存。禁用静默量化和未经记录的 CPU 卸载。
- [PUMA 官方权重](https://huggingface.co/H-EmbodVis/PUMA) 在同名 ModelScope 地址未找到，5090 到 Hugging Face 直连超时，hf-mirror 重定向回原站。复查官方发行源、校验一致的公开镜像和 5090 缓存。缺权重、场景或许可时记录具体阻塞，另一套照常推进。
- [DOMINO 版本](https://github.com/H-EmbodVis/DOMINO/tree/9c94f2d3a700fff3b65f041df4038d497139ed1f) 的 [客户端](https://github.com/H-EmbodVis/DOMINO/blob/9c94f2d3a700fff3b65f041df4038d497139ed1f/policy/PUMA/examples/Robotwin/eval_files/model2robotwin_interface.py#L534-L555) 传头部、左腕、右腕图像和语言，按权重配置组历史光流，输出重排为左右各 6 关节 + 夹爪。当前 Panda 为双视角、7 关节 + 夹爪。禁止截取一半动作、伪造相机或用其他控制器冒充 PUMA。ReflexBench 的公开成绩不作为本次复现值。

## M · 视觉定位驱动技能

1. inference 侧独立加载 [allenai/Molmo2-8B](https://huggingface.co/allenai/Molmo2-8B)，使用原生 pointing 格式，按 0–1000 坐标约定还原裁剪、缩放和原图位置。输出观测编号、查询、原文、目标点、类别与耗时。无有效点时拒答。
2. agent 复用 [sort_parcels.py](../../agent/ruabench/sort_parcels.py) 和 [grasp.py](../../agent/ruabench/grasp.py) 的相机标定、可见候选、抓放轨迹、逆解和场景控制约束。C-TR-02 用腕部画面指向可抓包裹，在点选区域判断箱或筒，抓后复核持物。C-TR-01 用外部画面指向指定编号物体并核验数字。禁止 Qwen4 回退。
3. 模型点必须决定候选归属。映射到同帧深度连通域，再用该域估计抓取中心。若多个目标歧义、无点、深度缺失、目标已离开可抓区则重观测。命令附观测时间和动作版本，实时组复核新鲜度。输出点与实际采用的抓取中心都留档。
4. 使用官方 offline 与 online-real-time 1× 时钟和评分。两组提示、权重、技能、裁剪与控制参数相同。历史 Qwen4 和 π0.5 只作背景，不推断纯模型优劣。已有几何先验、单次尝试限制均在报告披露。

## P · 原生动态策略

1. 按 [官方部署](https://github.com/H-EmbodVis/DOMINO/tree/main/policy/PUMA) 单独建环境，锁定权重、动作统计、光流与所需基础模型。用 demo_clean_dynamic 验证确有运动，按官方专家筛选流程为每项冻结前三个有效布局、实际种子和指令，两组共享，评测时不执行专家轨迹。
2. 离线保留 [原生同步循环](https://github.com/H-EmbodVis/DOMINO/blob/main/script/eval_policy.py)。动态物体在动作期间运动，等待模型时不额外推进。
3. 实时用独立推理服务，仿真线程按单调时钟以 1× 推进。观测送出 → 保持最近已提交目标并继续物理、动态物体更新和终局检查 → 返回后按原策略逐点执行 → 下一次请求。保留原动作段、顺序和采样历史，不跳点、不预取。维护同一物理时钟，避免 take_action 内外重复步进。只允许一个线程写控制，回合结束后丢弃迟到输出。
4. 自研实时组必须用时间轴证明推理等待期物理在走。若只能事后补步，标为延迟注入诊断，不计作实时。若无法保证动态轨迹与原生判分，实时组记未测，保留可验证的离线结果。

## 产物与回退

每轮记录模型版本、场景、指令、原始输入和输出索引、仿真与墙钟、预热、显存峰值、模型及请求 P50/P95、观测至首动作年龄、官方判分和视频。主表先报成功轮数/有效轮数、子任务与逐对胜平负，再解释差异。各任务至少一段离线/实时同布局同步录像，保留全部失败与退化。基础设施错误重试一次并留存两轮日志，真实任务失败不重抽。新适配器独立入口，关闭即可恢复原基线。未通过验收的部分单列，测试通过后提交实现和证据。
