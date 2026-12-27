# RPent Agent Runtime 与 RUABench 实时接入

源码静态分析 · RPent 2a78538 · RUABench e1cbd5195d · 单会话 C-TR-01。下文源码路径以各自仓库根目录为准。未实测 RPent 的取消延迟。

## 1　先解释 120 / 20

[当前策略](../../../agent/ruabench/grasp.py#L117) 默认返回 120 行控制量。每行重复当前七个关节位置，并将夹爪开度指定为 0.08 m。RUABench 的 ruabench/runner/config.py:66 默认每秒消费 20 行。

**默认等待 = 120 步 × 50 ms/步 = 6 秒仿真时间。** 命中目标且尚未到抓取位置时会缩短等待，进入抓取分支则换成规划轨迹。不要将默认等待复制为持物期间的保持动作，夹爪可能被打开。

[实时测试记录](../../../tests/ruabench/qwen4-35b-a3b-ninfer/cases/C-TR-01/realtime-seeds-1-5/README.md) 中 seed 1、2 的目标约 5.65 秒离开候选区，下一次检查在 6.2 秒。38 次 HTTP 请求的 P95 为 63.88 ms。缩短 WAIT 直接增加检查机会，标签背面不可见和圆筒读错仍需独立处理。

## 2　沿一次工具调用读源码

以下组合 API Planner、通用 Toolkit 与 RoboDojo 的策略工具。不同机器人实现拥有各自的执行边界。

```mermaid
sequenceDiagram
    participant P as API Planner
    participant T as Toolkit 工作线程
    participant S as RoboDojo Skill
    participant E as Env
    P->>T: await execute_tool
    T->>T: 申请独占、登记操作、检查取消
    T->>S: 同步调用处理函数
    loop 每个策略块
        S->>S: 检查取消和反馈可信度，调用 infer
        loop 每个控制步
            S->>S: 检查取消
            S->>E: step
            E-->>S: 已执行步与反馈
        end
    end
    S-->>T: 停止原因、已执行数
    opt 开启观测捕获的写工具
        T->>E: get_env_state
        T->>T: 发布 StepRecord
    end
    T-->>P: 释放准入，返回工具结果
```

| 组件与源码 | 已有能力 | 接入决策 |
|---|---|---|
| Planner · rpent/planner/api_loop.py:661、base.py:145 | 校验工具参数，登记调用，在线程执行同步工具，协程等待结果。其他协程可运行，本次工具结果仍需等待 | 保留规划、工具描述和结果协议。新增任务执行期间的事件监听。Qwen 只在目标改变、歧义或失败时重新规划，固定抓取允许直接走技能 |
| Flash · rpent/planner/flash.py:50 | 根据机器人和 recipe_tag 回放已登记程序。该入口未把 cancellation 传给 run_flash | 用于固定程序对照。程序内部仍需检查取消，不能假设回放自动可抢占 |
| Toolkit · rpent/tools/toolkit.py:96、406、477 | 只读调用可共享，写调用独占，等待中的写调用限制后续读。写后捕获完成才释放 | 保留单写者、调用预算和审计。长技能放专用执行器，独立观测走旁路。不能仅把相机工具标为只读 |
| Observation · rpent/tools/toolkit.py:553、rpent/session/records.py:155 | refresh_observation 申请独占，不消耗工具次数。记录能关联观测、动作和预测，PredictionRecord 面向 VLA | 复用历史记录，为云端技能另记 decision_id。实时帧走有界最新值缓冲，回执和控制事件单独可靠传递 |
| 历史同步 · robots/robodojo/env_client.py:342 | policy_observer 同步接收初始化、动作反馈、关闭事件，失败可使历史失信 | 保留顺序和错误处理，避免在回调内调用云模型。新相机帧不能补回缺失的动作确认 |
| Skill · robots/robodojo/primitives.py:104、198 | 每块先推理，逐步执行并检查取消，统计实际执行数和异常原因 | 借用停止原因与逐步检查结构。替换机器人动作格式、状态读取、轨迹生成与回执适配。云端可直接选择本地技能 |
| 外部桥 · robots/robodojo/xpolicylab/bridge.py:89 | expected_step 防乱序，只允许一个 pending，等待反馈 | 借用序号与回执校验。RUABench 要单独实现适配器，不能照搬通信协议 |

### 取消到底能停什么

```text
PlannerCancellation → 通知绑定任务取消
                    → execute_tool 捕获取消，保留 worker
                    → 独立控制线程 cancel_active_and_wait
                    → 暂停准入、标记排队和活动调用、触发回调
                    → 等工具退出、完成记录、清理 worker

设备侧另需验证     → 禁止旧版本继续下发 → 确认已执行前缀 → 确认保持状态
```

- rpent/planner/base.py:139、234 与 rpent/tools/toolkit.py:156、606。shield 保护清理，取消范围覆盖该 Toolkit。阻塞中的同步 RPC 仍可能延长退出时间。局部目标移动宜单独撤销相关技能，保留会话。
- rpent/code_policy/runtime.py:621 用回调终止受管代码运行进程，rpent/tools/mcp_tools.py:472 可取消本地异步请求。两者都无法据此证明远端副作用已撤回。
- robots/robodojo/toolkit.py:324 先等通用取消清理，再调用 pause_execution。env_client.py:387 仅置客户端 paused 标志。不能用此标志代替设备停稳回执。
- 对比 robots/robodojo/tools.py:337 的抓取循环，块前检查取消，块内根据高度与夹爪提前结束，缺少同样的逐步显式取消检查。robots/franka/tools.py:105 则整块交给 chunk_step。取消粒度由具体执行链决定。
- 超时若无法确认动作是否已执行，标记 UNKNOWN，停止新下发，核对实际状态和最后确认步。无法恢复可信历史时重置，避免重复抓取。

## 3　建议的单会话结构

```mermaid
flowchart LR
    E[Env 观测] --> F[最新帧与时间戳]
    F --> O[跟踪与异步读号]
    O --> G[事件与目标版本]
    G --> P[Planner 选技能]
    P --> S[本地 Skill 单写执行器]
    G -->|撤销旧版本| S
    S -->|短段| D[Env 控制]
    D -->|可靠回执| A[执行账本]
    A --> S
    A --> G
    A -->|结果与新观测| P
```

**最快验证路径**　保留同步工具直到技能结束，同时让观测和取消监听独立运行。若将工具改成立即返回 skill_id，必须把资源独占、最终观测和完成记录迁到执行器，否则工具一返回就可能提前释放机械臂。

**示例**　跟踪对象 17 离开抓取区，版本从 7 增至 8。停止向执行器追加版本 7 的动作，同时基于新帧重新规划。迟到的版本 7 读号结果只记日志。收到旧段已结束且状态允许切换的反馈后，才提交版本 8。已夹持时切换到保持夹持策略。只有视觉帧更新、目标仍有效时不递增版本，避免持续取消。

**接口限制**　RUABench 的 ruabench/runner/policy_client.py:349 等 execute 返回才继续当前策略循环。interactive.py:596 提供 observe 和 motion_state 分支，:630 拒绝重叠执行。先验证当前客户端能否在执行期间取得新帧以及帧是否新鲜。若只能在段尾取得观测，先缩短动作段。修改 runner 的实验与官方榜单结果分开记录。

## 4　按相同 seed 分步验证

| 对照 | 只改变一项 | 首要指标 |
|---|---|---|
| 120 → 10 → 5 步 | 候选在区间时缩短 WAIT，保留原提示与轨迹 | 每个目标离开前的独立送检帧数、检查间隔 P95 |
| 拆分读号和技能选择 | 模型读数字，本地匹配编号与跟踪对象 | 正确读号率、误抓率、抓取提交率 |
| 独立观测 | 在长技能期间持续采集并限制积压 | 执行期间新帧数、决策使用的帧龄 P95 |
| 取消与重规划 | 注入移出抓取区、旧预测迟到和回执超时 | 事件至确认停止、事件至首次修正、撤销后新增旧动作数、未知状态下重发数 |

每组同时记录任务得分与完成时间。统一使用仿真时间比较环境事件和执行结果，客户端耗时单独记录。命令已提交、动作已执行、任务成功分别统计。
