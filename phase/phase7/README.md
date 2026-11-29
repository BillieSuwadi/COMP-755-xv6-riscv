# Phase7 优先级老化

已完成 90 次有效测量和三个策略的完整上游回归。结论、图表与取舍见[实验报告](report.md)。

本阶段比较 RR、静态 Priority 和 Priority + aging。老化按连续就绪 tick 推导有效优先级，每 tick 提升四级，最低为 0。每次进入就绪状态从头计时。调度接口继续查询基础优先级。适用范围为 `CPUS=1`。 [设计](design.md) · [实施清单](implementation-plan.md)

在仓库根目录运行下列命令。宿主测试、三个策略的上游用户测试和接口检查结束后，脚本在隔离源码副本上连续启动 90 次 QEMU。每批运行写入独立的 `runs/` 子目录。

```sh
python3 phase/phase7/scripts/run.py
```

手工查看 aging 的启动方式如下。省略策略时沿用 Makefile 的 RR 默认值。

```sh
make CPUS=1 SCHED_POLICY=AGING qemu
```

完整回归需要当前项目的 Git checkout 和历史归档。若在新 checkout 中还原采集源包，还需复制 Phase4 的 `results/tested-source.tar.gz` 和 `results/source-bundle.json`，以及 Phase5 的 `results/`。这些历史文件分别供冻结的 Phase5 回归和 Phase6 输入校验使用。复制历史归档和配置后，按同一命令重新运行即可。

在正式批次之后，可以在指定的新目录中重算分析，无需启动 QEMU。核对脚本校验轨迹、统计、构建来源和上游日志。

```sh
python3 phase/phase7/reanalyze.py "$PWD" phase/phase7/runs/20261118T235658Z-2d8114ac phase/phase7/runs/offline-replay
python3 phase/phase7/audit.py "$PWD" phase/phase7/runs/offline-replay
```

返回[阶段总览](../README.md)。
