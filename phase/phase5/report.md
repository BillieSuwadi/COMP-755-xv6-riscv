# Phase 5 重复对比实验与评测报告

[运行与目录](README.md) · [实验协议](design.md) · [逐次结果](results/comparison.csv) · [统计表](results/statistics.csv) · [复算证据](results/audit.json)

## 验收结论

**Phase5在CPUS=1范围内完成既定目标。** 保持Phase4内核、用户负载与调度算法不变，完成五场景×两策略×六次，共60次有效测量、30对；每个场景恰好三次RR先、三次Priority先。10027条事件均完整，dropped=0；240个完整目标包含180个worker观测。180不是独立实验样本数，每组统计的n=6。

平均等待改善与低优先级尾部恶化同时出现；不能据此宣称Priority在所有负载下更好。

## 条件与版本

最终正式批次：`20261118T225119Z-3758ce93`；测量区间UTC 2026-11-18 22:52:24至22:56:09（美国东部同日17:52至17:56）。

```sh
python3 phase/phase5/scripts/run.py --preflight-tests
```

- 同一Phase4 native源码冻结副本，两策略预先分别构建；源码SHA-256与Phase4最终结果逐项一致，启动后实际检查策略/API。
- 五场景/参数/优先级向量不变，固定seed20261118；逐轮打乱场景，同一场景/轮次的两策略相邻，起始策略交替；[order.json](results/order.json)事前保存。
- 每策略一个排除统计的rehearsal；每次正式运行新QEMU、恢复相同pristine fs.img，两策略及全部单次的初始磁盘哈希一致。rehearsal不是guest热缓存。
- 持有workspace独占锁，先测试、构建/API/rehearsal，再串行采集；每次间隔0.25秒。采集期间没有另跑测试/编译，原始控制台亦未发现编译器调用。
- [metadata.json](results/metadata.json)记录UTC、工具版本、内核/磁盘/源码哈希。采集结束后源码一致性检查通过；[源包](results/tested-source.tar.gz)与[清单](results/source-bundle.json)保存实际未提交版本，不能只凭HEAD复现。
- [attempts.csv](results/attempts.csv)保留全部60条计划：valid60、failed0、not_started0，无自动重试或按性能剔除。

宿主共2160次抽样，未观察到额外的可见qemu-system-riscv64；监控错误0。load1范围1.3091–3.8115，均值1.7807；/proc/stat抽样busy比例范围0–0.5258。它们是描述性记录，不表示物理主机空闲，也未用于筛掉较慢样本。当前检测只识别RV64 QEMU，可见PID namespace以外、riscv32或其他宿主负载仍是限制。

## 怎样读统计

每次先汇总本次worker，再对同一场景/策略的六个运行值求均值、中位数、样本标准差(ddof=1)、最小/最大；所有这些字段均保留在statistics.csv。下表的“±”是样本标准差，**不是置信区间**；时间单位均为**百万原始RISC-V time CSR计数，不是秒**。ticks也完整保存在逐次/逐进程表中。

### 平均等待的重复结果

| 场景 | RR均值±标准差 | RR六次范围 | Priority均值±标准差 | Priority六次范围 |
| --- | --- | --- | --- | --- |
| equal | 10.158660 ± 0.091244 | 10.095637–10.336295 | 10.310700 ± 0.306104 | 10.146090–10.934080 |
| cpu | 10.172031 ± 0.062577 | 10.096369–10.250165 | 5.160962 ± 0.052149 | 5.100765–5.226709 |
| sleep | 0.120650 ± 0.007018 | 0.112110–0.131719 | 0.139434 ± 0.013173 | 0.116824–0.152880 |
| mixed | 8.836798 ± 0.217592 | 8.648269–9.204014 | 6.042003 ± 0.063405 | 5.945828–6.113528 |
| pressure | 12.243805 ± 0.142979 | 12.119736–12.521636 | 6.213968 ± 0.045522 | 6.143292–6.261996 |

### 周转与最长等待

周转列是六次worker平均周转的均值。最长等待列是“每次运行的最大worker就绪区间”的六次均值；括号是六次中的峰值，不能与累计等待混为一谈。

| 场景 | RR平均周转 | Priority平均周转 | RR最长等待：均值（峰值） | Priority最长等待：均值（峰值） |
| --- | --- | --- | --- | --- |
| equal | 15.304847 | 15.536169 | 2.009485（2.031842） | 2.005412（2.007016） |
| cpu | 15.346436 | 10.351669 | 2.005080（2.005485） | 10.314487（10.490366） |
| sleep | 19.543335 | 19.489117 | 0.022331（0.028339） | 0.021607（0.023112） |
| mixed | 27.447526 | 27.524348 | 1.443579（1.473811） | 11.924587（12.136945） |
| pressure | 24.615659 | 18.585666 | 1.002966（1.003322） | 12.403178（12.497792） |

cpu和pressure平均等待/周转明显下降；mixed平均等待下降，但平均周转没有同步改善。equal存在波动，sleep的等待本身很小；不凭六次样本作统计显著性或普遍性能优越性声明。所有观测值，包括equal的较慢运行，都保留在表与图中。

### 配对差值与优先级代价

[paired_differences.csv](results/paired_differences.csv)按相同场景/轮次计算PRIORITY−RR；负值表示该指标下降。[paired_statistics.csv](results/paired_statistics.csv)保存六对差值的分布。

| 场景 | 平均等待差值：均值±标准差 | 最长等待差值均值 |
| --- | --- | --- |
| equal | +0.152040 ± 0.346986 | −0.004074 |
| cpu | −5.011069 ± 0.064272 | +8.309407 |
| sleep | +0.018785 ± 0.013755 | −0.000725 |
| mixed | −2.794795 ± 0.187826 | +10.481008 |
| pressure | −6.029837 ± 0.182147 | +11.400212 |

[priority_statistics.csv](results/priority_statistics.csv)先在单次内部按priority/角色分组，再对六次汇总，避免把worker当独立重复。关键示例：

| 场景/worker | RR累计等待均值 | Priority累计等待均值 | RR单次最长等待均值 | Priority单次最长等待均值 |
| --- | --- | --- | --- | --- |
| cpu / priority4 | 10.031624 | 0.011250 | 2.005080 | 0.007332 |
| cpu / priority28 | 10.304050 | 10.326641 | 2.004408 | 10.314487 |
| pressure / priority0 | 12.116158 | 0.011997 | 1.002937 | 0.004472 |
| pressure / priority31 | 12.371452 | 12.415939 | 1.002596 | 12.403178 |
| mixed / priority24 sleep | 11.311412 | 16.098260 | 1.443579 | 11.924587 |

低者可能累计等待接近，但等待被集中成更长的一段；混合场景中的低优先级sleep worker连累计等待也增加。压力案例最终完成，只支持有限推迟与饥饿风险的观察，不证明持续高优先级负载下无饥饿。

## 响应、唤醒与其他指标

沿用Phase3：response=首次RUN−CREATE，常发生在worker设置优先级之前，所以只表示生命周期启动响应。runtime来自RUNNING记录区间，包含内核/记录开销，不是纯用户CPU时间；上下文边数为dispatch+deschedule，自身重新调度也计数。

本阶段配对1792个worker WAKE→下次RUN区间。先对每次运行的全部被观察唤醒区间求均值，再跨六次运行统计；同一运行的多个唤醒不是额外独立实验样本。没有WAKE应为null，本批所有分组均有观测。

| 场景 | RR运行内平均WAKE延迟的六次均值 | Priority对应均值 |
| --- | --- | --- |
| equal | 0.599083 | 0.640071 |
| cpu | 0.639384 | 5.149431 |
| sleep | 0.005375 | 0.006233 |
| mixed | 0.257825 | 0.268557 |
| pressure | 0.235841 | 6.202393 |

这些WAKE包含启动gate、pause及其他内核等待；cpu/pressure的较长值主要可从gate释放后的就绪等待理解，**不能解释为纯I/O或交互响应基准**。[wake_delays.csv](results/wake_delays.csv)记录每次配对的PID、sequence、原因和两套单位。

份额、Jain、吞吐与切换边数在comparison/process_metrics表中齐全。固定工作最终均完成，CPU/pressure全生命周期Jain接近1；这不证明中途公平。吞吐使用worker窗口与原始计数，不能直接称“每秒吞吐”。

## 图表与逐条证据

- [平均等待分布](results/waiting-distribution.png)：每个点是一个独立运行，箱线显示中位数/分布，六次全部可见。
- [周转分布](results/turnaround-distribution.png)、[最长等待分布](results/max-ready-wait-distribution.png)、[WAKE延迟分布](results/wake-delay-distribution.png)。
- 时间线使用预先指定的第一轮，绿色RUNNING、橙色RUNNABLE、灰色SLEEPING、蓝色USED；控制器排除，命令进程另列。

| 场景 | RR | Priority |
| --- | --- | --- |
| equal | [时间线](results/equal-RR-timeline.png) | [时间线](results/equal-PRIORITY-timeline.png) |
| cpu | [时间线](results/cpu-RR-timeline.png) | [时间线](results/cpu-PRIORITY-timeline.png) |
| sleep | [时间线](results/sleep-RR-timeline.png) | [时间线](results/sleep-PRIORITY-timeline.png) |
| mixed | [时间线](results/mixed-RR-timeline.png) | [时间线](results/mixed-PRIORITY-timeline.png) |
| pressure | [时间线](results/pressure-RR-timeline.png) | [时间线](results/pressure-PRIORITY-timeline.png) |

同目录有全部SVG。CSV在[trials/](results/trials/)，具体sequence/PID与timer后重选高者的核对见[manual-check.md](results/manual-check.md)。

## 测试、审查与复算

- 最终批次采集前，完整56项测试全部通过，包含真实QEMU集成及Phase5新增17项；[日志](results/preflight-tests.log)。
- 两策略schedtest/tracetest与各一份排除统计的rehearsal通过。60份正常轨迹均验证序号/状态/单CPU排他性、完整目标/优先级、配置/角色/计算校验值和分区恒等式。
- 两策略共3481次候选集合检查：其中1778次Priority严格优先选择检查，1703次RR检查允许忽略优先级；另有181次受控同级轮转核对，未发现违规。
- 独立只读审查发现5项Important，已用6个回归测试先复现、再修正；修正内容为preflight锁、失败账本/后处理状态、startup host身份及源包测试依赖。没有修改native或指标定义。剩余minor为只检测RV64 QEMU，已明确范围。
- 修正后重新完整测试和正式采集。本报告只使用最终六次，不与首批混合。[history/pre-review](results/history/pre-review/)保留首批元数据、60条账本、汇总与源包；完整原始首批仍在runs/20261118T224333Z-5c590984。选择最终批次基于工具修正，并非性能结果。
- 采集后作者对全部60份原始输出与CSV/meta/身份/优先级/规则/metrics逐份复算，独立重算均值、中位数、样本标准差、范围与配对差值，全部一致；源包内容哈希和240个目标的time/ticks分区恒等式通过。见[audit.json](results/audit.json)和可重复执行的[审计脚本](results/post-capture-audit.py)。审查时尚未完成的正式结果/报告由本次核对覆盖，保留证据便于复查。

Phase4已完成的RR/Priority完整75项上游测试仍是native回归证据；本阶段native哈希完全一致，**没有将它写成Phase5新跑的75项**。最终批次的新鲜证据是56项回归、两策略API和60次正常负载。

## 保留的限制

CPUS=1、五个固定负载、单台Ubuntu/QEMU环境、每组六次，不能外推多CPU或所有交互负载；无aging，未实现防饥饿；原始时间单位、记录开销、可见宿主范围均限制解释。原版RWX链接警告与Phase0单CPU日志crash触发限制仍保留，没有在本阶段被标成解决。

源码、用户原有编辑和暂存区保留；本阶段未提交或推送。Phase6/7可选工作未启动。
