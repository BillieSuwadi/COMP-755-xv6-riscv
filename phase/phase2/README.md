# Phase 2：调度记录与导出

目标：为 Phase 1 负载建立可信的调度轨迹，保留原版 RR 的进程选择规则。详细约定见 [design.md](design.md)，实际结果见 [report.md](report.md)。

历史报告为当时 schema1 的结果。Phase4 已新增兼容的 schema2 与实际优先级记录；当前重跑本入口仍显式使用 RR，输出 schema2。旧数据不改写，新协议见 [Phase4 设计](../phase4/design.md)。

## 任务与验收

- [x] 定义事件、状态、时间单位、序号、实验范围与溢出语义。
- [x] 最大 8192 条内核缓冲区；满后丢弃新记录并计数，不覆盖前缀。
- [x] 拥有者控制的清空、开始、停止、信息及分批安全读取接口。
- [x] 覆盖成功 fork、初次就绪、运行、timer 抢占、真实睡眠、普通/kill 唤醒、退出。
- [x] 所有锁在 sched/copyout 之前释放，热路径不打印、不动态分配。
- [x] stop 后用户程序导出 CSV；版本、参数、源码校验和及完整日志归档。
- [x] 所有权、坏指针、部分 copyout 失败、越界批量、重复控制、重置、拥有者死亡、溢出测试。
- [x] 手工小样例与三类负载轨迹检查；负载报告的 PID 与创建到退出轨迹交叉核对。
- [x] 最终重复实验、默认关闭/持续开启 tracing 的完整 usertests 与报告验收（结果见 report）。

验收标准：正常实验 dropped=0，序号连续、时间不倒退、每个目标的状态链闭合到 EXIT；同一 CPU 不能同时有两个被观察进程为 RUNNING；控制器以 ATTACH 标记既存进程边界。故意溢出必须报告不完整并被正常数据校验拒绝。

## 如何运行

在仓库根目录执行，无需额外 Python 包：

```sh
# API 测试、小样例、故意溢出和三类负载各三次，CPUS=1
python3 phase/phase2/scripts/run.py

# 再运行 tracing 关闭和开启两种条件下的完整上游 usertests
python3 phase/phase2/scripts/run.py --upstream-tests

# 全部新增宿主测试，包括真实 QEMU 集成
python3 -m unittest discover -s tests -v
```

使用 [configs/suite.json](configs/suite.json)；可通过 `--config PATH` 更换配置、`--output-root PATH` 更换运行目录。内核、用户程序和测试驱动复制到临时目录构建；不覆盖当前工作区磁盘。每次负载独立启动 QEMU。正常实验容量通常保持 8192，故意溢出测试固定为 4。

在 xv6 shell 中也可以直接执行：

```text
tracetest
tracebench 8192 tracecase
tracebench 8192 schedbench cpu 3 100 2000000 0
tracebench 8192 schedbench sleep 3 10 200000 2
tracebench 8192 schedbench mixed 4 20 10000000 2
```

`tracebench` 会 clear/start、fork/exec 目标、等待、stop，然后打印元数据与 CSV。目标失败或缓冲区溢出时返回非零；CSV 仍用于排查，不可当作完整测量。启用 tracing 的完整 usertests 通常会溢出，此项仅检查稳定性，不作为完整调度实验，其“上游测试通过”与“轨迹不完整”分别报告。

## 产物怎么看

每次 `runs/<编号>/` 内：

- `metadata.json`、`config.json`：配置、版本、源码和运行工具 SHA-256、通过/失败状态。
- `build.log`、`console.log`：编译及完整控制台（失败也保留）。
- `api-tests.log`：内核接口测试结果。
- `pilot.csv`、`pilot-meta.json`、`pilot-validation.json`：人工核对小样例。
- `cpu-N.csv`、`sleep-N.csv`、`mixed-N.csv`：每次负载轨迹，旁边有元数据、校验结论和命令日志。
- `overflow.csv` 及配套 JSON：故意溢出的不完整前缀，不能用于计算指标。
- `usertests.log`、`usertests-enabled.log`：启用回归选项时生成；上游失败的额外 `test-xv6.out` 会另存 detail 日志。

`results/` 保存精选证据、汇总 CSV、人工核对表及实现前的 Phase 1 源码快照。新 runs 默认忽略 Git，不自动覆盖精选 results。

## 源码位置与读取接口

| 文件 | 职责 |
| --- | --- |
| `kernel/trace.h` | 共享 ABI、常量、事件与元数据结构 |
| `kernel/trace.c` | 缓冲区、session、所有权和三个 syscall |
| `kernel/proc.c` | 状态转换记录点，RR 选择顺序不变 |
| `kernel/trap.c` | tick 递增改为锁内原子操作，避免记录时反向获取 tickslock |
| `user/tracebench.c` | 包装目标并在停止后导出 |
| `user/tracecase.c` | fork→pause→exit/wait 小样例 |
| `user/tracetest.c` | 接口与边界测试 |
| `tools/trace_format.py` | 格式、状态链、完整性与已知目标 PID 检查，不计算指标 |

接口为 `trace_ctl(operation, capacity)`、`trace_info(info*)`、`trace_read(events*, offset, count)`。操作为 CLEAR/START/STOP；必须先 clear 才能 start，active 时不能 clear 或读取事件；info 可在 active 时查询。读取每批最多 8 条，不消耗记录，失败后可重试。拥有者退出自动停止并释放所有权。

## 如何解读事件

CSV：`sequence,time,ticks,cpu,pid,ppid,event,old_state,new_state,policy,priority,reason`。

- `sequence` 决定同一会话中的全局顺序；同 tick 的多个事件不是重复记录。
- `time` 是硬件计数原始单位，`ticks` 是 uptime tick，不能混作相同单位。
- `SLEEP` 既可能来自程序 pause，也可能来自 exec/管道等内核等待；不能仅凭它推断设备类型。
- xv6 的 pause(n) 可以每个 timer tick 被唤醒、检查条件后再次睡眠，因此一次 pause 可能对应多组 SLEEP/WAKE。
- WAKE 的 cpu 是唤醒事件发生的 CPU，不是目标此刻获得 CPU；真正运行由 RUN 表示。
- CREATE 是成功 fork 发布前的逻辑创建点，不包含内存复制耗时；EXIT 是进入 ZOMBIE 的点，不是开始释放文件的时刻。
- 控制器以 ATTACH 中途进入，不能用于完整出生到结束指标；目标命令和 worker 必须完整。

记录范围是控制器及 start 后 fork 的后代，已有子进程/无关后台进程不追溯附着。未观察到任何目标运行的间隔不能直接解释为整台机器 idle。事件时间是钩子观测点，包含记录开销，不是精确的硬件上下文切换边界。

本阶段只验收轨迹正确性和运行稳定性。精确指标计算、异常分析与算法比较分别留给 Phase 3、Phase 4–5；Phase 0 的单 CPU 日志 crash 限制仍保留。当前正式验证范围为 CPUS=1，不能据此声称 SMP 已验证。

返回[阶段总览](../README.md)。
