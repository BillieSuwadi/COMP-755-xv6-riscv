# Phase 3：指标与验证设计

按既定交接目标实现 Python 解析/验证、调度指标、手算测试、首份 RR 表与时间线。仅修改宿主工具和阶段材料，不改内核、记录协议或调度规则。

## 输入与可信范围

读取 Phase 2 的 CSV、对应 meta/end JSON、独立 validation PID 清单、源运行 metadata/config。重复执行 Phase 2 的结构验证与完整生命周期检查，不能把先前的 passed 当成当前输入已验证。按源配置核对 worker 数量，按独立 PID 清单核对目标、父子身份；完全缺失的 worker 必须被发现。保存每份输入及 SHA-256，保留源运行源码/工具清单。仅 CPUS=1、schema 1、RR、成功子命令、无溢出可计算。

溢出、序号缺口、格式损坏、时间倒退、状态连接错误、缺失 EXIT/整个 worker、失败子命令均拒绝；不输出貌似正常的部分指标。不完整性通过失败原因说明，不拿 ATTACH 代替 CREATE。控制器是边界进程，明确排除；所有 CREATE→EXIT 完整目标（命令进程及 worker）均输出，worker 单独作为比较人群。

## 指标定义

每个事件记录 `time`（RISC-V time CSR 原始计数）和 `ticks`（uptime tick），分别计算并以 `_time` / `_ticks` 标记；不自动转换秒。sequence 解决同计数或同 tick 排序，零时长区间合法。

对完整进程，以成功 fork 的 CREATE 为 arrival，以 EXIT 为 completion：

- turnaround = EXIT − CREATE。
- response = 首个 RUN − CREATE（包括逻辑创建后到 READY 的 setup）。
- setup = USED 区间之和。
- waiting = RUNNABLE 区间之和（READY/WAKE/PREEMPT 至下个 RUN）。
- observed runtime = RUNNING 区间之和（RUN 至 PREEMPT/SLEEP/EXIT），包含用户态、内核态及钩子观测误差。
- sleeping = SLEEPING 区间之和（SLEEP 至 WAKE）。
- 必须验证 turnaround = setup + waiting + observed runtime + sleeping，两个时间域均成立。
- ready_interval_count、max_ready_wait：等待区间数与最大等待；包括零时长区间。
- dispatch_count=RUN 数；deschedule_count=PREEMPT+SLEEP+EXIT 数。
- scheduler_context_switch_edges=dispatch+deschedule，表示进程↔调度器的 swtch 边；包含重新选中同一 PID，不是“换成另一 PID”的次数。preempt_count 单独输出。

观测边界不是硬件精确切换点；CREATE 不含 fork 复制耗时，EXIT 在资源关闭之后，不能把结果叫完整系统调用耗时。

## 人群、比例与告警

每次实验指定 worker PID 人群，命令进程另列，控制器排除。

- worker_share_pct = worker runtime / 所有 worker runtime 总和；target_share_pct 则以所有完整目标为分母。二者都不是整机 CPU 利用率。
- Jain = (Σ worker runtime)² / (n × Σ runtime²)；硬件时间和 tick 各有结果，分母为零时为 null。这里只描述整个生命周期的累计运行分布，固定工作量全部完成可能自然接近 1，不能据此证明调度公平或无饥饿。
- worker 窗口 = 最早 worker CREATE 至最晚 worker EXIT；throughput = worker 数/窗口长度，保留原始计数单位；便于读表另输出每百万硬件计数完成数，不叫每秒吞吐。
- long_ready_wait = max_ready_wait_time ≥ 配置阈值，默认 2,000,000 原始计数。它是可解释的“长等待告警”，不是对饥饿的证明；记录阈值与触发 PID，不隐式换成秒。

## 验证与产物

先手算：立即运行、延后运行、抢占再运行、睡眠唤醒、多进程重叠、同 tick/零时长、零运行分母，再验证错误与不完整输入。随后分析 Phase 2 已归档的 10 份有效轨迹，验证溢出被拒绝；再采集一组新的 Phase 2 三类重复实验，检验真实数据路径。

标准库负责解析与指标；Matplotlib Agg 生成独立 PNG/SVG 时间线。不添加 LLM SDK，不要求 Conda，不做新调度器比较。每次结果在 phase/phase3/runs/，精选输入校验、进程/实验 CSV、图表、手算核对和报告在 results/。Phase 0 已知 crash 限制原样保留。
