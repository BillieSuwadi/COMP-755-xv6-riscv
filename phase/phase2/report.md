# Phase 2 实验与验收报告

[任务与运行方法](README.md) · [设计](design.md) · [精选汇总](results/summary.csv)

验证日期：2026-11-16 美国东部时间（运行编号使用 UTC，日期为 2026-11-17）。

## 结论

Phase 2 在 CPUS=1 范围内完成：实现了实验子树调度记录、拥有者控制、安全导出及完整性检查；保持原版 RR 选择顺序，没有优先级调度或 Phase 3 指标引擎。当前可进入 Phase 3 的轨迹解析与指标验证。

最终正常实验运行编号：`20261117T005258Z-0f98b0cb`。API 测试通过，小样例与三类负载各三次（共 10 份完整轨迹）通过；全部正常轨迹 dropped=0。另有一份故意溢出轨迹，正确拒绝其作为正常数据。

## 实际产出

- 内核最大 8192 条、保留前缀的记录缓冲区，默认关闭。
- CREATE、READY、RUN、PREEMPT、SLEEP、WAKE、EXIT，另用 ATTACH 明确控制器边界。
- trace_ctl/info/read 系统调用；停止后分批 copyout，不暴露可写内核内存。
- tracebench 导出、tracecase 小样例、tracetest 接口与边界测试。
- 按序号、时间、状态链、单 CPU RUNNING 排他性和完整目标 PID 集合进行校验。
- 每次独立日志、参数、源码/运行工具 SHA-256；修改前的可构建源码保存于 [pre-phase2-source.tar.gz](results/pre-phase2-source.tar.gz)，校验和见 [pre-phase2-metadata.json](results/pre-phase2-metadata.json)。未提交源码的 HEAD 不是实际代码的完整标识。

## 正常负载实验

```sh
python3 phase/phase2/scripts/run.py
```

使用与 Phase 1 相同的负载参数，全部 CPUS=1；每次重复重新启动 QEMU。

| 负载 | 三次事件数 | 每次完整目标进程数 | 三次丢失数 | 三次 PREEMPT 事件数 | 负载内部整体经过 tick |
| --- | --- | --- | --- | --- | --- |
| cpu | 73, 73, 70 | 4：目标命令 + 3 worker | 0, 0, 0 | 16, 16, 16 | 16, 16, 15 |
| sleep | 218, 218, 218 | 4：目标命令 + 3 worker | 0, 0, 0 | 0, 0, 0 | 20, 20, 20 |
| mixed | 286, 284, 286 | 5：目标命令 + 4 worker | 0, 0, 0 | 14, 13, 14 | 42, 42, 42 |

控制器另有 ATTACH 记录，不算完整生命周期目标。PREEMPT 只是观察到的 timer 让出事件数，不自动等于切换到另一个进程的次数。各次事件数量可以不同，不能要求运行轨迹逐字相同。所有 worker 的计算结果仍通过 Phase 1 独立校验。

每次的 `.csv`、`-meta.json`、`-validation.json` 已精选归档到 results/；原始命令输出和完整控制台在本机 runs/ 对应目录。

## 人工核对与接口测试

小样例共 33 条事件、两个新建目标进程，全部完整；见[人工核对表](results/manual-check.md)。状态序列与 fork / pause / exit / wait 对应；同 tick 内事件靠 sequence 和原始 time 区分。

[API 日志](results/api-tests.log)覆盖：容量和批量边界、非法操作、重复 start/stop、active 状态禁止 clear/read、拥有者和外部进程权限、坏指针与跨地址空间边界 copyout 失败、非消耗重读、停止后稳定、clear 重置、拥有者死亡释放、kill 唤醒原因、溢出计数与连续前缀。

故意容量 4：保留 4 条，丢失 17 条，attempted=21。导出 complete=0，正常校验明确拒绝；只在故意溢出测试中验收它的失败报告是否正确。

## 默认关闭对照与影响范围

在同一带记录钩子的内核中，另外以未启用 tracing 的 Phase 1 运行器执行三类负载各三次：`20261117T004817Z-6714702f`。证据见 [关闭记录的汇总](results/disabled-control-summary.csv) 与 [元数据](results/disabled-control-metadata.json)。

这些 tick 级、少量重复的经过时间只能作为运行对照；不能据差异很小就宣称开销为零。开启实验还多了 tracebench 包装进程与控制调用。要量化记录开销，需要单独控制测量边界、提高时间精度并增加重复，本阶段不作开销百分比结论。

## 上游回归

回归运行：`20261117T004723Z-fdd696f2`，执行 `python3 phase/phase2/scripts/run.py --upstream-tests`。

- tracing 默认关闭：完整 75 项 usertests，`ALL TESTS PASSED`，驱动退出码 0。
- tracing 持续开启：同样完整 75 项通过，目标退出状态 0；记录缓冲区溢出，丢失 270030 条，complete=0，不得用于调度指标。
- 回归所用内核各源文件 SHA-256 与最终正常实验一致。之后只补强宿主校验与用户接口测试，没有修改内核实现。

证据：[回归元数据](results/regression-metadata.json)、[关闭记录的完整测试日志](results/usertests-disabled.log)、[开启记录的测试摘要](results/usertests-enabled-summary.log)。摘要仅省略不完整的 8192 行 CSV 前缀，原始完整日志保存在回归 run 目录并记录 SHA-256。

新增宿主测试执行 `python3 -m unittest discover -s tests -v`，实际记录见 [host-tests.log](results/host-tests.log)。本轮包括原 Phase 1 七项和 Phase 2 八项，共十五项。

独立审查发现并修正：不能只检查“已有进程”的链，必须核对负载输出的所有 worker PID 及父子关系，避免整段遗漏被误判完整。已加入缺失整个 worker 的负例，复查通过。

## 限制与后续

- 当前只正式验收 CPUS=1；内核锁不等于 SMP 轨迹已验证。
- 记录范围是会话控制器和随后创建的后代，不是全系统；控制器自身是截断边界。
- time 为硬件计数，ticks 为 uptime；调度记录点不是精确硬件切换边界，含观测开销。
- 不在调度热路径 printf；导出在 stop 后，但缓冲区写入仍有成本。
- 尚未计算响应、就绪等待、CPU runtime、公平性，也未实现新调度策略。
- Phase 0 单 CPU 日志 crash 触发限制未解决，本阶段没有将其改成通过。
- 原版 RWX LOAD 段链接警告仍有记录，未为消除警告改动链接布局。
- 所有改动保留在当前工作区，未擅自提交、推送或改动用户暂存文件。

下一阶段应先使用手算轨迹测试 Phase 3 指标，再将本阶段无溢出的实验数据作为真实输入；任何溢出或目标缺失都要拒绝。
