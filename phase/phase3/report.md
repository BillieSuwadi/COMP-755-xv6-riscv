# Phase 3 实验与验收报告

[任务与运行方法](README.md) · [指标定义](design.md) · [RR 结果表](results/rr-overview.csv) · [手算核对](results/manual-check.md)

验证日期：2026-11-16 美国东部时间（运行编号采用 UTC，日期为 2026-11-17）。

## 结论

Phase 3 在 CPUS=1、RR、trace schema 1 的既定范围内完成：严格输入验证、区间重建、指标计算、手算核对及首份 RR 表和时间线均已通过。未改动内核、用户程序、Makefile 或调度算法，可以进入 Phase 4 的优先级规则设计。

- 归档数据：10 份完整轨迹、41 个完整目标进程指标，其中 worker 人群观测 31 条（pilot 1 + 三类负载 30）。
- 新采集数据：另外 10 份完整轨迹、41 个完整目标指标；两组不混成同一次实验。
- 每次分析执行 3 个手算 fixtures、41 条独立期望值核对，全部通过。
- 故意溢出在两组分析中均被拒绝；坏格式、缺失进程和失败发布路径有回归测试。
- 全部 33 项自动化测试通过：Phase 3 新增 18 项，原有 15 项继续通过（包含真实 QEMU 集成）。

## 输入与复现

归档数据分析运行：`20261117T014435Z-2ce6842e`。
新轨迹采集运行：`20261117T012102Z-bc08ddbf`；新数据分析运行：`20261117T014435Z-d61a4e36`。

```sh
python3 phase/phase3/scripts/run.py
python3 phase/phase2/scripts/run.py --output-root phase/phase3/runs/fresh-traces
python3 phase/phase3/scripts/run.py --input-root <上一步打印的目录>
```

精选归档分析位于 results/，新采集分析位于 results/fresh/；均保存真实输入拷贝、源 metadata/config、每份 CSV/meta/独立身份清单的 SHA-256、分析器 SHA-256 与 Python/Matplotlib 版本。程序重新计算状态链并核对 worker 集合，不沿用旧 passed 作为当前数据正确性的替代。

## RR 基线结果解读

下表只统计三次重复中的 worker（命令进程另列，控制器排除）。时间列用“百万原始 CSR 计数”方便阅读，**不是秒**。每次精确值、重复差异和 ticks 指标均在 [experiment_summary.csv](results/experiment_summary.csv)，每个进程在 [process_metrics.csv](results/process_metrics.csv)。

| 负载 | 平均首次响应 | 平均就绪等待 | 平均观测运行 | 平均睡眠 | 平均 Jain（time） | 长等待告警/worker 观测数 |
| --- | --- | --- | --- | --- | --- | --- |
| cpu | 0.699371 | 10.244364 | 5.203864 | 0.000000 | 0.999837 | 9/9 |
| sleep | 0.014036 | 0.097707 | 0.076671 | 19.488349 | 0.996585 | 0/9 |
| mixed | 0.769026 | 8.752858 | 5.382783 | 13.292129 | 0.997894 | 0/12 |

解释：计算型进程在 CPU 上轮流执行，明显存在就绪等待；休眠型进程大部分生命周期处于 SLEEPING，不能将其误算成等待；混合负载中两种行为同时存在。三类配置不同，不能用这张表排名调度算法性能，当前也没有另一种算法。

默认长等待阈值为 2,000,000 原始 time 计数。CPU 组告警是“最长就绪等待达到阈值”，不是已证明饥饿；这些进程实际均完成。Jain 接近 1 描述的是整个完整生命周期的累计运行分布；相同固定计算最终全部完成，本来就可能接近 1，不能据此断言运行过程公平。阈值、PID、分派/切出次数与人群分母均保留在表中。

## 时间线

- [CPU 时间线 PNG](results/cpu-1-timeline.png) / [SVG](results/cpu-1-timeline.svg)
- [休眠时间线 PNG](results/sleep-1-timeline.png) / [SVG](results/sleep-1-timeline.svg)
- [混合时间线 PNG](results/mixed-1-timeline.png) / [SVG](results/mixed-1-timeline.svg)
- [小样例 PNG](results/pilot-timeline.png) / [SVG](results/pilot-timeline.svg)

绿色 RUNNING、橙色 RUNNABLE、灰色 SLEEPING、蓝色 USED。横轴为相对会话开始的硬件计数/一百万，不是秒；命令进程与 worker 分开标注，控制器不画入完整生命周期。所有区间的原始数值见 [intervals.csv](results/intervals.csv)。

## 正确性与拒绝路径

[手算核对](results/manual-check.md)明确区分 setup、首次就绪等待、总等待和响应。两套时间域均逐进程检查 turnaround = setup + waiting + runtime + sleeping。

已覆盖立即运行、延后、抢占再运行、睡眠唤醒、多个重叠进程、同 tick、零时长/零分母；零分母返回 null，不产生 NaN/Infinity。控制器只有 ATTACH，不伪造其到达/结束指标。

输入层拒绝：溢出、缺失序号/EXIT/整个 worker、身份/父子关系错误、不合理状态/时间、坏列、重复 JSON 键、非标准非有限数字、CSV 内嵌结束标记及尾部垃圾、EOF 未闭合引号。失败分析保留输入与原因；表格/JSON/图在全部生成后发布，绘图后期失败也不会残留指标表。实际拒绝证据见 [rejections.json](results/rejections.json)。

独立代码审查发现的 CSV 尾部截断和后期失败发布问题已修正，并进一步启用严格 CSV 引号检查；对应负例均先复现失败再修正。复查无剩余重要问题。

## 验证边界与遗留问题

- 硬件时间是钩子间观测值，不是精确硬件切换或纯用户态执行时间；统计人群仅本次实验子树。
- 上下文切换字段为进程与调度器之间的边数，重新选回同一 PID 也计数；PREEMPT 单独列出，不混作 PID 替换次数。
- 轨迹生命周期从成功 fork 发布前的逻辑 CREATE 到 ZOMBIE，和 Phase 1 的令牌/收集区间不同。
- 吞吐保留原始时间单位，CPU 份额不是整机利用率，未观察区间不能自动视为整机 idle。
- 三次重复只用于本阶段验证，正式跨算法统计留到 Phase 4–5；多 CPU、LLM 均未实施。
- 本阶段没有重复 75 项上游完整测试：未改 native 源码，源码 SHA-256 已与 Phase 2 回归版本逐文件核对，证据见 [native-source-check.json](results/native-source-check.json)。完整新宿主测试仍重跑既有真实 QEMU 集成；新采集再次验证了 Phase 2 API、小样例、负载和溢出。
- Phase 0 的单 CPU 日志 crash 限制保留，未改成通过；现有用户文件与暂存区未改动，未提交或推送。

下一阶段先明确优先级范围、方向、默认值、继承、同级轮转、抢占与饥饿处理规则，再实现并使用同一指标口径比较。
