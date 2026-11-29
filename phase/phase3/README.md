# Phase 3：Python 指标计算

目标：将 Phase 2 的完整调度轨迹转换为可核对的进程指标、实验表和原版 RR 时间线。定义见 [design.md](design.md)，结果见 [report.md](report.md)。本阶段不修改内核或用户程序，不添加新调度算法。

本报告及 results 是 Phase3 当时的历史证据。Phase4 已扩展内核和 schema2；共享工具继续读取旧数据，本入口仍限定 RR。历史源码/分析器哈希标识当时版本，不要求与后续阶段的新代码相同；当前两策略对照见 [Phase4](../phase4/README.md)。

## 任务与验收

- [x] CSV、meta/end JSON、源运行配置和独立 PID 清单重新校验。
- [x] 拒绝溢出、缺失序号/EXIT/整个 worker、坏状态、时间倒退、坏列、重复 JSON 字段、非有限数字及破损 CSV 引号。
- [x] 重建 USED / RUNNABLE / RUNNING / SLEEPING 区间，分别以 time 与 ticks 计算。
- [x] 响应、周转、直接等待、观测运行、睡眠、setup、分派与切换边数。
- [x] worker 人群份额、Jain、窗口吞吐、可配置长就绪等待告警。
- [x] 手算 fixtures 与字面量期望值，含立即运行、延后、抢占、睡眠、重叠及零时长。
- [x] 归档轨迹与新采集真实轨迹评测；坏数据和故意溢出拒绝。
- [x] Matplotlib 生成首份 RR 结果表与 PNG/SVG 状态时间线。
- [x] 最终全套测试、独立审查及报告归档（实际结果见 report）。

验收条件：手算与程序一致，每个完整进程在两种时间单位下都满足分区恒等式；正常真实轨迹通过，坏数据不能生成正常指标；控制器边界、单位、统计人群和限制均明确。

## 如何运行

在仓库根目录：

```sh
# 分析已保存的 Phase 2 精选轨迹，不启动 QEMU
python3 phase/phase3/scripts/run.py

# 使用自己的一次 Phase 2 运行目录
python3 phase/phase3/scripts/run.py --input-root phase/phase2/runs/某次运行编号

# 更改分析人群选择、重复次数、长等待阈值、是否绘图
python3 phase/phase3/scripts/run.py --config phase/phase3/configs/suite.json

# 全部自动化测试，包含既有真实 QEMU 集成
python3 -m unittest discover -s tests -v
```

单独分析需要 Python 及 Matplotlib（默认绘图；配置 `plot_timelines=false` 时只需标准库）。本机依赖已存在，无需安装 pandas、Conda 或 LLM SDK。完整测试仍需要 xv6 工具链和 QEMU。

需要新采集数据时，先执行 Phase 2 入口，再把打印的运行目录传给 Phase 3：

```sh
python3 phase/phase2/scripts/run.py
python3 phase/phase3/scripts/run.py --input-root <上一步打印的目录>
```

Phase 3 不隐式重跑内核实验。输入目录需要 Phase 2 生成的 `metadata.json`、`config.json`、各轨迹的 CSV/meta/validation，以及用于拒绝验证的 overflow 文件。

## 指标怎么读

每个完整目标进程都有一行；`role=command` 是负载父进程，`role=worker` 是本次统计人群。pilot 的子进程也被选作 worker 人群，仅用于小样例核对。控制器只有 ATTACH 边界，因此被排除。

| 指标 | 定义 |
| --- | --- |
| arrival | CREATE：成功 fork 发布前的逻辑创建点 |
| response | 首次 RUN − CREATE |
| turnaround | EXIT − CREATE |
| setup | USED 区间之和 |
| waiting | RUNNABLE 区间之和 |
| runtime | RUNNING 区间之和，是钩子间观测值，包含用户态、内核态与记录误差 |
| sleeping | SLEEPING 区间之和，不能当作就绪等待 |
| max_ready_wait | 单次最长就绪等待 |
| dispatch_count | RUN 次数：调度器切入进程 |
| deschedule_count | PREEMPT + SLEEP + EXIT 次数：进程切回调度器 |
| scheduler_context_switch_edges | 上述两种切换边数之和；可能切回同一 PID，不等于更换 PID 次数 |
| preempt_count | timer 导致的 PREEMPT 次数，单独列出 |

两个时间单位分别以 `_time`、`_ticks` 结尾。time 是 RISC-V time CSR 原始计数，**不是秒或纳秒**；ticks 是 uptime 的粗粒度计数。同 tick 的区间可以为 0，而硬件计数区间为正。图上除以一百万只为方便读数，不是单位换算成秒。

对每个完整进程检查：`turnaround = setup + waiting + runtime + sleeping`。不要用 turnaround − runtime 计算等待，因为其中还含睡眠和 setup。进程生命周期指标也不能直接和 Phase 1 的启动令牌至收集结束区间混作同一指标。

## 份额、公平性与告警的边界

- `worker_share_pct`：只在同一次轨迹的 worker 中分配累计观测运行时间；`target_share_pct` 则包括命令进程。都不是整机利用率。
- `worker_jain_time/ticks`：相同人群的 Jain 分布指标。分母为零时输出空 CSV 单元/JSON null；不能填造为 0 或 1。
- 所有进程都完成固定工作量时，Jain 接近 1 可能是工作量相同的自然结果，不能证明期间调度公平或不存在长等待。
- 吞吐窗口是最早 worker CREATE 至最晚 worker EXIT。`worker_throughput_per_time_unit` 保留每硬件计数单位，`workers_per_million_time_units` 便于读表，均不能标成“每秒”。
- `long_ready_wait` 按配置阈值比较最长就绪等待；默认 2,000,000 原始 time 计数，只是长等待告警，不是“已证明饥饿”。
- PID 只在单份轨迹内标识进程；跨重复实验用运行编号 + dataset + PID 区分，不能只按 PID 合并。

## 文件与产物

| 位置 | 内容 |
| --- | --- |
| `tools/trace_dataset.py` | 严格 JSON/CSV 加载，源配置与独立目标身份核对 |
| `tools/metrics.py` | 状态区间重建、指标、份额及告警 |
| `tools/visualize.py` | Matplotlib PNG/SVG 时间线 |
| `fixtures/` | 合成手算轨迹、元数据与独立字面量期望 |
| `configs/suite.json` | 分析配置 |
| `runs/<编号>/inputs/` | 实际被分析的输入拷贝，含源元数据和配置 |
| `metadata.json` | 状态、输入/分析工具哈希、Python/Matplotlib 版本 |
| `handchecks.csv` | 每条手算期望与程序结果对照 |
| `process_metrics.csv` | 每个 dataset/PID 的完整进程指标 |
| `experiment_summary.csv` | 每次实验的 worker 人群指标 |
| `intervals.csv` | 可逐段核对的状态区间 |
| `analysis.json` | 机器可读的完整计算结果 |
| `*-timeline.png/svg` | pilot、cpu-1、sleep-1、mixed-1 的状态时间线 |
| `rejections.json` | 对故意溢出的拒绝证据 |

新运行不会自动覆盖 `results/`。指标表、JSON 与图先在临时目录生成，全部成功后才发布；失败保留输入和诊断，状态为 failed。读取任何产物仍应先检查对应 `metadata.json` 的 status=passed。

## 范围与后续

本阶段是原版 RR 的指标可信性验证；每类三次的结果不能代替后续正式重复统计或跨算法比较。Phase 4 再设计优先级规则并实现新算法；Phase 5 才做同负载对比和更多重复。Phase 0 单 CPU 日志 crash 限制继续保留。

返回[阶段总览](../README.md)。
