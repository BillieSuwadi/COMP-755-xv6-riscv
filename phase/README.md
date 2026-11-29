# 分阶段实验入口

初始总体规划见根目录 [project_plan.md](../project_plan.md)（保留用户编辑内容）；最新实施状态以本页及各阶段报告为准。本目录按阶段组织任务、运行脚本、配置和实验材料。

| 阶段 | 主题 | 状态 |
| --- | --- | --- |
| [Phase 0](phase0/README.md) | 环境、原版基线和已知问题 | 基本验证通过；单 CPU 日志 crash 限制仍未关闭 |
| [Phase 1](phase1/README.md) | CPU、休眠、混合负载 | 已提供程序与脚本；实际验证见阶段报告 |
| [Phase 2](phase2/README.md) | 调度记录与导出 | CPUS=1 验收通过；完整轨迹与回归结果见报告 |
| [Phase 3](phase3/README.md) | Python 指标计算 | CPUS=1 RR 指标、手算核对、真实轨迹与时间线验收通过 |
| [Phase 4](phase4/README.md) | 优先级调度 | CPUS=1 静态优先级、RR保留、规则与初步对照验收通过 |
| [Phase 5](phase5/README.md) | 重复对比与可视化 | CPUS=1验收通过；60次正式测量、每组6次，分布/配对/优先级代价见报告 |
| [Phase 6](phase6/README.md) | 可选 AI 解读 | 本地 DeepSeek 评测完成。压力单题六项引用通过，综合回答需人工复核 |
| [Phase 7](phase7/README.md) | 优先级老化 | 单 CPU 三策略对照完成，90 次有效测量，详见报告 |

## 文件放在哪里

- `kernel/`：唯一一份内核源码，Phase2加入记录，Phase4加入可选静态优先级；默认仍是RR。
- `user/schedbench.c`：Phase 1 三种模式共用的 xv6 实验程序。
- `tools/xv6_runner.py`：宿主侧源码快照、进程清理、日志与 QEMU 控制。
- `tools/trace_dataset.py`、`metrics.py`、`visualize.py`：严格加载、调度指标与时间线；共享 CSV/状态检查在 `trace_format.py`。
- `tools/experiment_stats.py`、`host_observer.py`、`experiment_plots.py`：Phase5配对顺序/运行级统计、宿主观测/锁和重复分布图。
- `tests/`：宿主脚本测试及真实 QEMU 集成测试。
- `phase/phaseN/README.md`：任务清单、运行方法、源码索引、验收条件。
- `scripts/`：本阶段在 Ubuntu 运行的入口；使用 `python3`，无需额外 pip 依赖。
- `configs/`：阶段需要的参数配置。
- `runs/<UTC时间>-<随机后缀>/`：一次运行的原始日志、配置、元数据和 CSV。
- `results/`：经过挑选的小型结果与图表，可以纳入 Git。
- `report.md`：本阶段结论、实际证据和未解决问题。

目录按需建立，未来阶段只提供 README，不创建虚假结果或空脚本。

## 复现与数据规则

1. Phase 0–2 的 QEMU 入口在临时源码副本中构建，结束后删除副本；Phase 3 分析已保存的输入，不隐式启动 QEMU。当前工作区的构建产物和磁盘镜像不被重置。
2. Phase 0 使用原版标签；Phase 1 使用当前工作区的 Makefile、kernel、user、mkfs 和上游测试脚本。
3. 运行记录包含 Git HEAD、工作区状态、实际源码 SHA-256、工具版本、参数和宿主命令退出码。工作区有未提交代码时，HEAD 不能单独代表实际运行源码。
4. 每次运行使用独立目录；失败和超时也留下元数据与日志。重复实验每次重新启动 QEMU。
5. 新生成的 runs 默认不进入 Git，精选 results 和报告进入版本管理；首次基线历史日志作为小型证据例外保留。
6. 历史日志中的缺失字段标为未知，不补造时间戳或复验结果。
7. `passed` 只表示本次选定套件通过。Phase 0 的 smoke 通过不代表完整 crash 通过。
8. 历史报告/哈希对应当时源码；后续阶段改动不回写旧结果。Phase4的当前完整源码及工具另有tested-source归档。

运行全部新增宿主测试：

```sh
python3 -m unittest discover -s tests -v
```

需要已安装的 RISC-V 工具链和 QEMU。测试使用真实系统，不需要网络、sudo、Conda 或 API key。
