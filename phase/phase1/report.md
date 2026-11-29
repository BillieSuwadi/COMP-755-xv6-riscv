# Phase 1 验证报告

验证日期：2026-11-16。当前仅实现原版调度器的参数化实验负载，没有 tracing 或新调度算法。

## 实际完成

- 一个 xv6 程序 `user/schedbench.c`，提供 cpu、sleep、mixed 三类模式。
- 配置与脚本、独立结果目录、日志/元数据/CSV、参数检查、子进程退出检查、超时清理。
- worker 使用管道开始屏障，父进程在全部完成后统一打印；测量区域不做频繁终端输出。
- 对每个 worker 的校验值与请求迭代数的理论 LCG 结果独立核对，而非仅比较 worker 彼此一致。
- 原版内核文件与 baseline 标签一致；Makefile 只增加用户程序构建条目。

## 运行与证据

最终默认配置运行编号：`20261116T233014Z-cc30a94d`。

```sh
python3 phase/phase1/scripts/run.py --verify-inputs
```

宿主脚本退出码 0，CPUS=1；三类负载各重复三次，共九次均通过。每次重新启动 QEMU。
[实际配置、工具版本和源码校验和](results/metadata.json)、[整体结果](results/summary.csv)、[worker 结果](results/workers.csv)、[原始控制台](results/console.log)。

| 负载 | 三次整体经过时间（tick） | 解释 |
| --- | --- | --- |
| cpu | 15, 15, 15 | 多个持续计算 worker 完成固定计算 |
| sleep | 20, 20, 20 | 每个 worker 计算后进行十次、每次两 tick 的休眠 |
| mixed | 42, 42, 42 | 两个持续计算 worker 和两个计算/休眠 worker 混合 |

这些模式的工作量不同，表格不能用来给模式或算法作性能排名；三次相同也不能证明无抖动或 CPU 分配公平。

完整上游回归运行编号：`20261116T232532Z-a370aca1`，执行：

```sh
python3 phase/phase1/scripts/run.py --verify-inputs --upstream-tests
```

该源码快照包含 schedbench 和新增 Makefile 条目。完整 75 项 usertests 输出 `ALL TESTS PASSED`，驱动退出码 0。
[回归元数据](results/regression-metadata.json)、[上游测试日志](results/usertests.log)。回归后仅补强宿主结果校验与失败日志归档，C 负载和内核未再变动；最终默认复跑和新增回归测试覆盖这些宿主修正。

## 自动化验证

```sh
python3 -m unittest discover -s tests -v
```

共 7 项测试通过：真实 QEMU 中三类小负载各重复两次；检查计算校验值和最低休眠时间；拒绝非法配置和 xv6 参数；拒绝不可能的耗时与一致但错误的计算；外部命令失败与超时保留日志；上游驱动详细失败控制台在临时目录删除前归档。

独立审查发现的两项问题已修正：失败时归档 `test-xv6.out`，以及按请求工作量验证 checksum。测试先复现问题，再运行修正后的测试。

## 边界与遗留问题

- elapsed_ticks 是经过时间，包含等待、休眠和系统调用；整体还包含令牌发放、结果收集和退出等待，不含 fork 创建阶段。
- worker 的时间起点是拿到启动令牌后，不能解释为创建时间或首次响应时间。
- 当前不能计算精确 CPU runtime、就绪等待、上下文切换或公平性。
- 构建仍有原版 RWX LOAD 段警告，未修改上游链接布局。
- Phase 0 单 CPU 日志 crash 触发限制仍存在；本阶段未声称解决它，也没有重新运行 crash。
- 本次代码尚未提交，因此 HEAD 只代表基础提交；实际构建源码以元数据中的 SHA-256 清单为准。
- Phase 2–7 尚未实施。下一步应先设计与验证调度事件模型，再进行指标分析。
