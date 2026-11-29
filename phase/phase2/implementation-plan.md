# Phase 2 Implementation Plan

> 本会话按 executing-plans 实施，使用 TDD、verification-before-completion 与最终 requesting-code-review。用户已要求按既定目标继续实施。

**Goal:** 原版 RR 上实现实验范围调度记录、安全导出和可复验测评。
**Architecture:** kernel/trace.c 有界缓冲区；proc.c 状态转换钩子；三个 syscall；user/tracebench.c 导出；tools/trace_format.py 进行轨迹完整性检查。
**Tech Stack:** xv6 C / RISC-V、Python 标准库、QEMU。
**Spec:** [design.md](design.md)。

## Global Constraints

- 不改变调度选择、优先级或睡眠唤醒语义；默认禁用 tracing。
- 不修改用户 project_plan.md、Project_structure.md、.idea 或其暂存状态；不提交/推送。
- CPUS=1；默认缓冲区 8192，批量读取最多 8；新事件溢出丢弃并明确拒绝正常分析。
- 保存 Phase 1 源码快照与已有结果，不将当前 HEAD 当成未提交源码的完整版本。

## Review Focus

- 状态锁、trace 锁和 tickslock 的锁序；不得带新锁 sched 或 copyout。
- clear/start/stop/读取的所有权、重启、坏指针、越界批量、拥有者死亡。
- 同 tick 排序、完整生命周期、取消 sleep 不误记、kill 唤醒也必须记录。
- 溢出必须保留证据但不能误报正常完整数据。
- 热路径无 printf/分配，导出放在 stop 之后，回归测试有实际证据。

## Task 1: 先建立失败测试和导出契约

Files: tests/test_phase2.py、tools/trace_format.py。
- [x] 真实 QEMU 运行入口集成测试先因缺失入口失败。
- [x] 手工轨迹夹具验证正确链、缺失序号/不合理状态/溢出拒绝。

## Task 2: 内核记录与系统调用

Files: kernel/{trace.h,trace.c,proc.h,proc.c,main.c,trap.c,defs.h,syscall.h,syscall.c}、user/{user.h,usys.pl}、Makefile。
- [x] 实现 trace_ctl/info/read，所有错误路径返回 -1，不消耗记录。
- [x] 插入生命周期与真实状态转换，RR 选择逻辑不变。
- [x] 实现拥有者退出释放，会话代际不混淆。

## Task 3: 用户导出与接口测试

Files: user/{tracebench.c,tracecase.c,tracetest.c}。
- [x] 接口不变量测试；小样例可逐事件人工核对。
- [x] 停止后才打印 CSV，子命令失败或溢出明确失败。

## Task 4: 宿主实验与回归

Files: phase/phase2/{scripts/run.py,configs/suite.json}。
- [x] 独立构建、运行、归档、验证；小样例、三类负载、故意溢出。
- [x] 各负载三次；运行关闭 tracing 的完整 usertests，及启用 tracing 的 usertests（回归重点是功能稳定，可能预期溢出）。
- [x] 完整宿主测试通过，复用 Phase 1 负载校验。

## Task 5: 报告与独立审查

- [x] README 任务清单、接口和运行方法；report、精选 trace、人工核对表、汇总结果。
- [x] 独立审查并修正重要问题，验证后报告真实通过项和限制。

## 执行记录

- 已在修改内核前保存 pre-phase2-source.tar.gz 和源码 SHA-256，当前用户未提交状态完整保留。
- 沿用现有功能分支与工作区，不创建额外 worktree。

- Task 1 complete：先记录入口缺失的失败，再建立手算轨迹和错误数据测试。
- Task 2 complete：有界 buffer、syscalls、状态转换与锁序实现，内核 SHA-256 在最终实验与两种回归条件间一致。
- Task 3 complete：安全导出、人工样例、用户接口边界测试通过；新增 kill 唤醒和跨界 copyout/停止后越权测试。
- Task 4 complete：最终 10 份完整轨迹 + 故意溢出拒绝，默认三类各三次；完整上游 75 项在关闭/开启 tracing 下均通过；开启回归缓冲区预期溢出，只作为功能稳定性证据。
- Task 5 complete：报告、精选 CSV、手工核对表及导航已归档；独立审查的 worker 全生命周期覆盖缺口已修正，复查无重要问题；十五项宿主测试通过。
- Ruling：不自动提交 Phase 1 或本阶段，保留用户暂存区；以预修改源码归档和实际源码 SHA-256 固定实验输入。
- Ruling：开启 tracing 的完整 usertests 包含嵌套 fork/kill 与海量事件；只验收上游通过及导出元数据，明确不可用于指标，不要求它像正常负载一样完整。
