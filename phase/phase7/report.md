# Phase7 优先级老化实验报告

**在单 CPU 压力场景中，aging 将优先级 31 的最长连续就绪等待均值缩短了 39.6%。优先级 0 的平均周转增加了 9.0%，吞吐差值有正有负。** 六轮配对都出现了低优先级等待缩短和高优先级周转增加。 [逐次配对](results/priority_paired_differences.csv) · [分组统计](results/priority_paired_statistics.csv)

## 压力场景

时间指标以百万原始 RISC-V time CSR 计数表示。每格为六次独立 QEMU 运行的均值和样本标准差。吞吐为每百万计数完成的 worker 数，使用 worker 观测窗口。

| 指标 | RR | 静态 Priority | Priority + aging |
| --- | ---: | ---: | ---: |
| 优先级 31 最长连续就绪等待 | 1.002313 ± 0.000042 | 12.344587 ± 0.101594 | 7.451595 ± 0.021060 |
| 优先级 0 周转 | 24.581062 ± 0.458900 | 12.357375 ± 0.101913 | 13.465892 ± 0.159922 |
| 场景吞吐，六次均值 | 0.080793 | 0.080516 | 0.080561 |

- Aging 减去静态 Priority。优先级 31 的最长等待差值为 −4.893 ± 0.110 百万计数，六轮范围 −5.049 到 −4.758。优先级 0 的周转差值为 +1.109 ± 0.175，范围 +0.855 到 +1.325。
- 吞吐均值差约 +0.000045，配对范围为 −0.001125 到 +0.001477。这批样本不足以判断稳定的吞吐变化。
- RR 的低优先级最长等待仍更短。Aging 的低优先级等待仍超过 Phase5 沿用的两百万计数告警阈值。该策略在这组负载中缓解长等待，饥饿风险仍需在更长或持续到达的负载下研究。

## 五个场景

下表先取每次运行所有 worker 中最长的连续就绪等待，再对六次求均值。单位为百万原始 CSR 计数。优先级分组数值以首表为准。

| 场景 | RR | 静态 Priority | Priority + aging |
| --- | ---: | ---: | ---: |
| equal | 2.006 | 2.005 | 2.005 |
| cpu | 2.005 | 10.312 | 5.431 |
| sleep | 0.021 | 0.022 | 0.021 |
| mixed | 1.442 | 11.877 | 5.447 |
| pressure | 1.003 | 12.345 | 7.452 |

CPU 和混合场景也出现尾部改善。同优先级和休眠场景三种策略的尾部接近。平均周转的变化取决于负载。CPU 场景由静态 Priority 的 10.331 升至 aging 的 11.739，混合场景则由 27.497 降至 26.656。每个场景的逐次数据、均值、中位数、标准差和范围见统计表。 [逐次结果](results/comparison.csv) · [统计表](results/statistics.csv) · [最长等待分布](results/max-ready-wait-distribution.png) · [周转分布](results/turnaround-distribution.png)

## 轨迹如何解释结果

Aging 每经过一个连续就绪 tick 提升四级，有效优先级最低为 0。获得 CPU 后，下一次进入就绪状态从头计时。并列时沿用循环游标，轨迹继续记录配置的基础优先级。

第一轮 aging 压力轨迹里，基础优先级 31 的 PID 6 在事件 37 唤醒，等到事件 55 被调度。期间经过八个 tick，轨迹原始时间差为 7,449,946。事件 54 刚对优先级 0 的 PID 5 执行定时器抢占，此时 PID 6 的有效优先级已经到 0，可以参与同级选择。六轮 aging 压力实验均观察到老化改变分派。按记录范围重算 aging 的 1,760 次调度候选选择和 6 次受控同级轮转，未发现违反预定规则。 [压力原始轨迹](results/trials/013-pressure-1-AGING/trace.csv) · [Aging 时间线](results/pressure-AGING-timeline.png) · [静态 Priority 时间线](results/pressure-PRIORITY-timeline.png) · [RR 时间线](results/pressure-RR-timeline.png)

## 验证和复现

正式批次为 `20261118T235658Z-2d8114ac`，采集时间 2026-11-19 00:06:22 至 00:11:59 UTC。沿用 Phase5 五个负载及参数，三策略各六次，共 90 次有效测量。每场景覆盖全部六种策略排列。同一冻结源码分别编译，磁盘初始哈希一致，每次重启 QEMU。90 份轨迹共 15,105 条事件，丢失为 0，覆盖 270 个 worker 观测和 360 个完整目标。宿主 3,227 次抽样均未观察到额外的可见 RV64 QEMU，抽样范围受 PID 可见性限制。 [账本](results/attempts.csv) · [源包](results/tested-source.tar.gz) · [采集元数据](results/metadata.json)

- RR、静态 Priority 和 aging 均通过 75 项完整上游用户测试，也通过调度 API 与轨迹 API 检查。测试后各策略做了一次排除在统计之外的预演。 [RR 上游日志](results/RR/usertests.log) · [Priority 上游日志](results/PRIORITY/usertests.log) · [Aging 上游日志](results/AGING/usertests.log)
- 采集前 63 项宿主测试通过。审查发现分优先级配对汇总混合了不同指标，以及同级检查漏掉一部分并列候选。修正后，从全部 90 份原始输出复算，按指标分别汇总并验证每组 n=6。预期改善与否作为结果记录。正式采集的 90 条记录全部纳入最终结果。修正后的完整宿主回归 65 项通过。 [复算版本](results/post-capture-analysis.json) · [复算核对](results/audit.json) · [宿主回归](results/post-review-tests.log)
- 分析结果沿用 Phase5 的生命周期定义及原始计数单位。启动响应和 WAKE 延迟分别测量，Jain 按累计份额计算。六次固定负载比较用于描述观察值。Phase7 验收限于单 CPU、此次负载及四级每 tick 的参数。

复现入口和历史依赖见阶段说明。采集源包对应当时运行版本，最终分析的源文件哈希单独记录。 [复现命令](README.md)
