# Phase 5：重复对比与可视化

状态：CPUS=1验收通过，60次正式测量、每组n=6，56项回归通过。正式结果见[报告](report.md)。本阶段只新增宿主实验工具，不修改Phase4的native实现。

目标：相同负载/优先级向量、CPUS=1，比较保留的RR分支与静态Priority分支；默认每组6次、五场景两策略共60次、30个配对。报告每次值、样本标准差、范围、配对差值及低优先级代价。

```sh
python3 phase/phase5/scripts/run.py --preflight-tests
```

先完整回归，再分别编译、检查API、进行明确排除的rehearsal；随后按预先保存的固定种子顺序串行测量。不要在测量期间另开QEMU或运行集成测试。每次新建guest并恢复相同初始fs.img；不自动重试或删除失败样本。结果写入新的runs目录，不覆盖results。

锁覆盖preflight；测试中只有显式smoke子进程可通过继承的已锁FD使用同一reservation。即使缺少工具/测试失败，也保留所有计划not_started条目。指标/WAKE/压力证据后处理失败会回写对应trial与账本，绘图错误则属于整批失败。

源包包含native、工具、脚本、测试、配置和Phase2/3被测试读取的历史输入。复现时将其解包到同一上游xv6版本的独立Git checkout中，再运行上述命令；源包不含.git，宿主仍需已安装工具链和Matplotlib。HEAD仅为背景，实际版本由source-bundle.json中的哈希定义。

`--config PATH`指定配置；正式配置必须保留五个Phase4负载、至少5次。`--smoke`允许较小配置用于诊断，但metadata.formal=false，不能作为正式验收证据。`--output-root PATH`改变输出位置。

- [实验协议](design.md)、[实施任务](implementation-plan.md)、[默认配置](configs/suite.json)。
- [运行入口](scripts/run.py)：冻结/构建/串行采集、验证、后处理。
- [统计](../../tools/experiment_stats.py)：运行顺序、描述统计、匹配差值、WAKE配对。
- [宿主观测与锁](../../tools/host_observer.py)、[分布图](../../tools/experiment_plots.py)。
- [测试](../../tests/test_phase5.py)：字面量统计、配对、失败保留、锁、监控和真实QEMU smoke。
- [正式结果](results/statistics.csv)、[逐次值](results/comparison.csv)、[分优先级结果](results/priority_statistics.csv)、[逐条核对](results/manual-check.md)、[复算证据](results/audit.json)。

每个trial保存console/output、trace.csv/meta、独立worker身份/优先级证据、规则检查、metrics、wake配对、host-samples与trial UTC/镜像哈希。attempts.csv记录全部计划运行的valid/failed/not_started；任一无效则整批failed且不发布完整统计。

读取顺序：report.md → statistics.csv → comparison.csv → priority_statistics.csv → paired_statistics.csv → 具体trial。statistics中n指独立QEMU运行，标准差ddof=1；空白是缺失，不是0。图表每个点对应一次运行，第一轮时间线预先指定，不按结果挑选。时间为原始CSR计数（图中除以百万），不是秒。response是CREATE到首次RUN；WAKE延迟包括gate/pause/其他内核唤醒，不称纯I/O延迟。

返回[阶段总览](../README.md)。
