# Phase 4 Implementation Plan

> 本会话按 executing-plans、TDD、verification-before-completion、requesting-code-review 推进。用户已授权按既定目标实施。

**Goal:** 保留 RR、实现并验证静态 Priority，同负载同记录方式评测。
**Architecture:** 构建选择策略；proc 存优先级、系统调用与调度分支；schema2 实际记录；共用 Phase3 指标；阶段 runner 执行规则与对照实验。
**Tech Stack:** xv6 C、Python 标准库/Matplotlib、QEMU。
**Spec:** [design.md](design.md)。

## Global Constraints

- CPUS=1；0–31、小值优先、默认16、fork继承、exec保留、同级轮转、timer抢占、无aging。
- 默认RR保留；不改历史结果，不改用户规划/暂存文件，不提交或推送。
- trace v1仍可读；v2同字段、实际策略和优先级、PRIORITY/USER事件。
- 对照使用相同版本的负载、参数、优先级配置和记录逻辑。

## Review Focus

- 优先级选择和同级游标不能被进程表首槽垄断，不带多余锁切换。
- 构建参数切换必须重编译，启动/上游驱动不能默默切回RR。
- 必须先所有worker设置完成再释放屏障，核对index、priority、PID、完整轨迹。
- PRIORITY仅分割运行区间，兼容旧数据，不能伪造切换计数。
- 压力/长等待不是无限饥饿证明；所有失败/溢出保留且不得当正常数据。

## Task 1: 测试与基线保存
- [x] 修改前保存可构建源码和SHA-256。
- [x] 写真实QEMU端到端失败测试、优先级变化/选择错误的手工负例。

## Task 2: 内核与协议
- [x] kernel/sched.h、proc字段/调度分支/三个自身API、Makefile策略stamp。
- [x] schema2 PRIORITY事件、实际优先级、导出；v1/v2验证与指标兼容。

## Task 3: 负载与规则验收
- [x] schedbench可选向量、ready ACK、index/priority输出与宿主验证。
- [x] schedtest验证范围/继承/exec/隔离；轨迹验证最高优先级和同级轮转。

## Task 4: 实验、回归、报告
- [x] 两种策略同源码、五场景各三次，比较表、图、长等待证据。
- [x] 两策略完整上游user tests，Priority启用记录回归；全部宿主测试。
- [x] 独立审查、修正、报告与导航归档。

## 执行记录
- 修改前已保存 pre-phase4-source.tar.gz；保留所有既有未提交内容。

## 最终执行记录

- Task1 complete：修改前源码归档；入口缺失、协议不支持、优先级误标/不一致等负例先失败再修正。
- Task2 complete：静态优先级选择、同级游标、三个自身API、构建stamp和schema2；保留RR与旧schema1读取。
- Task3 complete：ACK屏障、独立WORKER优先级与trace交叉核对；范围/继承/exec/隔离、timer、轮转、低优先级推迟、唤醒下一调度点有证据。
- Task4 complete：最终30份完整轨迹120个目标，RR/PRIORITY各75项完整user tests通过，Priority tracing开启也75项通过（海量记录预期溢出不可计算）；全39项宿主测试通过；独立审查修正并复查通过。
- Ruling：旧回归日志移动后原metadata保持不改，用curated relocation映射说明，新runner修正引用；不补造历史元数据。
- Ruling：Priority不实现立即唤醒yield或aging；只验收已写明的timer/下一调度点规则和CPUS1。
- Ruling：采集期间存在宿主并行验证，仅作初验；正式更高重复统计留给Phase5，不把均值或Jain当普遍优越性。
