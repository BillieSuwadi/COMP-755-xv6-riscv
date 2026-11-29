# Phase 4 实验与验收报告

[任务与规则](README.md) · [设计](design.md) · [完整比较表](results/comparison.csv) · [逐进程指标](results/process_metrics.csv) · [规则证据](results/manual-check.md)

验证日期：2026-11-16 美国东部时间（运行编号使用 UTC，日期为2026-11-17）。

## 结论

Phase 4 在 CPUS=1 范围内完成：保留 RR，新增静态优先级、接口与继承规则；用同源码、同参数、同优先级向量、同 schema2 记录完成两策略对照。五场景各三次，共30份正常完整轨迹、120个完整目标（90个worker观测），均无丢失。完整用户测试未发现新增回归。

这是功能验证与初步对照，不是所有场景下 Priority 更优的证明，也不是正式多CPU或统计显著性评测；后者留给 Phase5。

## 明确实现的规则

- 0–31，小数值优先，默认16；非法值拒绝；只能修改自己，返回旧值。
- fork继承当时值，exec保留；之后的父进程修改不影响已有子进程。
- Priority每次选最小优先级就绪进程，同级循环游标轮转；RR原版扫描分支保留并忽略排序字段。
- 保留timer抢占；新就绪/唤醒/自身修改在下一个调度点生效，不承诺立即唤醒抢占。
- 不aging；持续高优先级就绪时低者可能饥饿，有限压力案例仅展示推迟与风险。
- Make参数SCHED_POLICY选择，两策略不手改源码；已实际验证RR→PRIORITY→RR的重建与运行查询。

## 数据与版本

最终矩阵：`20261117T021924Z-aa4d0697`；回归：`20261117T021053Z-856016fe`。

```sh
python3 phase/phase4/scripts/run.py
python3 phase/phase4/scripts/run.py --upstream-tests
```

最终矩阵已包含独立审查后的优先级交叉校验与RR入口固定修正。回归使用的内核/用户程序/Makefile源文件逐项SHA-256与最终矩阵相同；其后仅补强宿主校验，没有修改native实现。

[metadata.json](results/metadata.json)记录源码、工具版本、构建和状态。两种策略从同一冻结源码分别构建，每个负载重启QEMU。新运行并不覆盖精选results。

[tested-source.tar.gz](results/tested-source.tar.gz)保存最终实际源码与宿主脚本，[source-bundle.json](results/source-bundle.json)记录校验和。修改前的可构建native源码另存pre-phase4-source.tar.gz。未提交工作不能只用HEAD代表；历史Phase1–3数据保留，不用新数据覆盖。

## 同负载比较结果

下表每个数值为三次的worker均值；时间列为**百万原始CSR计数，不是秒**。最长等待列取三次所有worker中的最大单次就绪等待。每次原值在comparison.csv、各PID在process_metrics.csv，份额/Jain/吞吐与上下文边数沿用Phase3定义。

| 场景 | RR 平均等待 | Priority 平均等待 | RR 平均周转 | Priority 平均周转 | RR 最长等待 | Priority 最长等待 |
| --- | --- | --- | --- | --- | --- | --- |
| equal | 10.167614 | 10.223677 | 15.311859 | 15.441935 | 2.004717 | 2.004966 |
| cpu | 10.224884 | 5.241347 | 15.415919 | 10.469185 | 2.005081 | 10.517053 |
| sleep | 0.107757 | 0.120936 | 19.593280 | 19.616128 | 0.019985 | 0.019868 |
| mixed | 9.019808 | 6.016455 | 27.673148 | 27.530899 | 1.589690 | 11.940216 |
| pressure | 12.564202 | 6.326818 | 25.311237 | 18.923430 | 1.003551 | 12.696798 |

解释：

- equal中两策略都验证了同级轮转；数值接近不代表实现逐指令相同。
- cpu中高优先级较早完成，使平均等待/周转下降，但最低者的最长连续等待明显增加。不能只挑平均值下结论。
- sleep主要消耗在休眠，较小的就绪等待差异不足以证明普遍性能优越。
- mixed同时显示高优先级服务与低优先级推迟；可在时间线中对照。
- pressure中优先级31的有限工作最终完成，但其单次等待比RR长；这展示静态策略的风险，并不是无限饥饿的实验证明。

长等待阈值为2,000,000原始计数。CPU场景告警人数可能减少，但尾部等待更长，所以“告警更少”不能直接等价于“更公平”。完整固定工作最终完成时Jain接近1也不能证明过程中公平。

生命周期response从CREATE到首次RUN，worker首次运行往往发生在设置优先级之前；不能将它解释成配置完成后的首次响应。新增ACK确保计算启动前全部优先级已设置，但生命周期指标仍包含配置/启动开销。

## 规则验收证据

每次正常轨迹都重新核对：序号、两套时间单调、状态链、单CPU运行排他性、完整PID集合、worker index和角色、预期计算校验值、配置/报告/轨迹优先级一致，以及每个被观察候选集合中的最高优先级选择。违反即失败，不把坏数据加入比较表。

- 所有Priority正常选择检查零违规；RR有允许忽略更高优先级字段的选择证据。
- equal各重复都有至少3次实际同级轮转检查，包含timer PREEMPT。
- cpu的Priority worker按4→16→28退出。
- 压力样例记录timer抢占后再次选择同一高优先级PID，和低优先级的长就绪等待。
- mixed包含更高优先级唤醒后、下一调度点优先选择高者的样例。

具体PID与sequence见 [manual-check.md](results/manual-check.md)。每个策略目录保留原始命令输出、CSV/meta、validation、priorities、rules和metrics JSON。图的PID优先级映射见该核对表及process_metrics.csv。

## 图表入口

| 场景 | RR | Priority |
| --- | --- | --- |
| 同级轮转 | [PNG](results/RR/equal-1-timeline.png) | [PNG](results/PRIORITY/equal-1-timeline.png) |
| 不同优先级CPU | [PNG](results/RR/cpu-1-timeline.png) | [PNG](results/PRIORITY/cpu-1-timeline.png) |
| 休眠 | [PNG](results/RR/sleep-1-timeline.png) | [PNG](results/PRIORITY/sleep-1-timeline.png) |
| 混合 | [PNG](results/RR/mixed-1-timeline.png) | [PNG](results/PRIORITY/mixed-1-timeline.png) |
| 有限压力 | [PNG](results/RR/pressure-1-timeline.png) | [PNG](results/PRIORITY/pressure-1-timeline.png) |

同目录有SVG可导出。绿色RUNNING、橙色RUNNABLE、灰色SLEEPING、蓝色USED；控制器排除，命令进程另列。横轴除一百万只为读数，不是秒。

## 回归与测试

- RR关闭tracing：完整75项usertests，ALL TESTS PASSED，退出码0。
- Priority关闭tracing：完整75项usertests，同样通过。
- Priority开启tracing：完整75项通过，child_status=0；缓冲区按设计丢失265583条，complete=0，只作功能回归，不能用于指标。
- 全部39项宿主测试通过（原有33项+Phase4六项）；原有Phase1/2集成还故意继承SCHED_POLICY=PRIORITY来验证RR专用入口不会误标。

证据：[RR上游日志](results/regression/RR-usertests.log)、[Priority上游日志](results/regression/PRIORITY-usertests.log)、[开启记录摘要](results/regression/PRIORITY-enabled-summary.log)、[回归元数据](results/regression-metadata.json)、[宿主测试日志](results/host-tests.log)。开启记录的原始完整输出仍在回归run中，摘要只省略不完整CSV前缀且记录原始SHA-256。旧回归run中上游日志被移动后的路径映射另行归档，原metadata未改写；新入口已修正日志引用。

独立审查发现并修正两项P2：配置/报告优先级与trace值需要交叉核对；RR专用入口必须显式固定策略。另拒绝无变化PRIORITY事件。对应负例先失败后通过，复查无剩余重要问题。

## 限制与下一步

- 只验收CPUS=1，不声称跨CPU严格优先级已验证。
- 不aging，静态高优先级可能长期压制低者；尚未实现任何防饥饿策略。
- 记录点间runtime不是纯用户态或硬件精确CPU时间；候选校验限定观察范围，非整机后台进程审计。
- 本阶段有宿主并行验证负载、每组只有三次，不能据小差异作统计显著性或普遍优越性结论。
- Phase5应控制宿主干扰、统一测量区间、增加至至少五次并报告每次值/变化范围，再做正式比较。
- 原版链接RWX LOAD warning及Phase0单CPU日志crash触发限制继续保留；本阶段没有将其改成通过，也未新增未解释的上游回归失败。
- 用户原有文件和暂存内容保留，本阶段未提交/推送。
