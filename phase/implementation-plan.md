# Phase 0–1 Implementation Plan

> 执行方式：本会话按 executing-plans 顺序实现，使用 TDD 和最终独立审查。

**Goal:** 按阶段保存实验任务、脚本、配置和证据，提供原版基线复验与三类 RR 负载。
**Architecture:** 内核与用户程序保留原位置；共享宿主辅助代码在 tools/；阶段脚本在 phase/。每次在临时源码副本中构建运行，避免污染当前镜像。
**Tech Stack:** xv6 C、Python 3 标准库、GNU Make、RISC-V GCC、QEMU。
**Spec:** ../project_plan.md 与会话中已确认的 phase/ 目录方案。

## Global Constraints

- 不改内核、调度算法、系统调用或上游测试脚本。
- 保留用户 project_plan.md 的工作区和暂存区内容；不代用户提交或推送。
- Phase 0 从 baseline-xv6-verified 的原版源码构建；Phase 1 使用当前工作区源码。
- 不声称 Phase 1 已测得 CPU runtime、等待时间、首次响应时间或公平性。

## Review Focus

- 脚本失败、超时、QEMU 提前退出必须保留日志、返回非零并清理进程。
- 非法参数必须拒绝；子进程失败不能产生成功结果。
- 每次运行目录唯一；完整记录源码校验和、配置、版本、运行状态。
- 保留 Phase 0 已知失败，不把三 CPU 通过替代单 CPU 结果。
- 多进程同步启动、计算不被优化掉，测量区间内不频繁打印。

## Task 1: 宿主运行和结果归档

Files: tools/xv6_runner.py, tests/test_phase_runners.py。
Interfaces: Run 管理结果目录和命令；Qemu 管理启动、命令、超时与清理；snapshot 生成构建用源码副本。

- [x] 写端到端测试：运行 Phase 1 小负载，校验重复次数、worker 数量、成功标记及元数据；运行并确认因缺少脚本失败。
- [x] 实现唯一运行目录、命令日志、超时清理、源码快照和 QEMU 控制。
- [x] 增加非法配置、失败命令、超时保留证据的测试。

## Task 2: Phase 0 整理与复验

Files: phase/phase0/{README.md,report.md,scripts/run.py,runs/,results/}, docs/phase0-validation.md。
Interfaces: python3 phase/phase0/scripts/run.py --suite smoke|usertests|crash|all --cpus N。

- [x] 归档现有原始日志，写清来源和未知字段，不补造历史运行元数据。
- [x] 实现从原版 tag 导出、工具检查、干净构建、单 CPU 启动和 forktest；可选完整上游测试。
- [x] 运行 smoke 及完整 usertests；已有 crash 结果归档，保留待排查任务。

## Task 3: Phase 1 负载与运行

Files: user/schedbench.c, Makefile, phase/phase1/{README.md,report.md,configs/suite.json,scripts/run.py}。
Interfaces: schedbench MODE WORKERS ROUNDS WORK SLEEP_TICKS；MODE=cpu|sleep|mixed。宿主脚本 --config PATH --verify-inputs。

- [x] 实现单一参数化驱动，管道作为开始屏障；父进程收集并统一打印结果；检查 fork/pipe/read/write/wait。
- [x] 实现三类负载配置、重复运行、参数验证、CSV 汇总与完整输出解析。
- [x] 运行端到端测试、默认重复实验与上游回归测试。

## Task 4: 导航和报告

Files: phase/README.md, phase/phase{0,1}/README.md, phase/phase{0,1}/report.md, .gitignore。

- [x] 写任务清单、运行方法、验收条件、源码索引和结果边界。
- [x] 为 Phase 2–7 建立“未实施”导航，按需创建实际产出目录。
- [x] 独立审查，修复重要问题，运行最终检查并报告证据。

## Progress / rulings

- 用户已确认目录方案并要求实施，沿用当前工作区；不额外创建 worktree。
- 不改用户暂存内容、不自动提交；新增可审阅文件留在工作区。
- 新负载统一到一个参数化 xv6 程序，减少重复代码，三种模式分别配置、验收。


## 执行记录

- Task 1 complete：首次端到端测试因入口不存在而失败，随后真实 QEMU 测试通过；失败和超时路径均有测试。
- Task 2 complete：历史日志已归档；原版完整 75 项 usertests 复验通过，最终 smoke 通过；单 CPU crash 调查仍是 Phase 0 的明确待办。
- Task 3 complete：默认三类各重复三次通过；加入负载后的完整 usertests 通过。
- Task 4 complete：导航、配置、报告、精选证据已落盘；独立审查两项 P2 已修正，7 项测试通过，复查无剩余重要问题。
- Ruling：不重跑历史 crash 来消除失败记录，本次只归档既有结论并提供复验入口；后续诊断另立任务。
- Ruling：Phase 1 默认参数经预跑后延长，使 CPU 负载持续多个 tick；最终配置与最终结果一起归档。
