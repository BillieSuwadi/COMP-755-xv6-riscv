# Phase 2：调度记录设计

本阶段按已确认目标实施：保留原版 RR 选择规则，单 CPU 优先；记录、导出、核对轨迹，不实现调度指标引擎或新策略。

## 方案与范围

采用有锁、有界、实验子树范围的内存缓冲区。相比全系统记录，它避免 shell/无关进程污染与启动时已有进程的完整性歧义；相比循环覆盖，保留最早记录并统计后续丢失便于识别不完整实验。内核热路径不打印、不分配内存、不访问文件。

控制进程 clear/start 后附着到当前 session；只有它及随后成功 fork 的后代进入该 session。控制进程以 ATTACH(RUNNING→RUNNING) 表示中途进入观察，不能伪装为出生；随后创建的目标进程具有完整创建至退出轨迹。已有子进程不会追溯附着。会话停止不会改变任何进程调度状态。

## 事件

版本 1，字段为 sequence、time、ticks、cpu、pid、ppid、event、old_state、new_state、policy、priority、reason。

- time：RISC-V time CSR 原始单位；不与 uptime tick 混用，不在本阶段转换秒。
- ticks：全局 uptime tick 的原子采样，不获取 tickslock，避免 tickslock→p.lock→trace.lock 的逆序死锁；定时器仍在原 tickslock 下更新，只改用原子加法。
- sequence：每次尝试写入增加，从 0 开始；同一 session 保留事件为连续前缀。
- cpu：记录发生的 CPU，WAKE/CREATE 可以指唤醒者/创建者所在 CPU，不表示目标正在该 CPU 执行。
- ppid：成功 fork 时的父 PID，存在进程字段中，避免在热路径无锁访问 parent 指针。
- policy=RR、priority=0（保留字段，没有新增优先级语义）。

事件与状态：ATTACH RUNNING→RUNNING；CREATE UNUSED→USED（成功 fork 的逻辑创建点）；READY USED→RUNNABLE；RUN RUNNABLE→RUNNING；PREEMPT RUNNING→RUNNABLE（当前仅 timer 调用 yield）；SLEEP RUNNING→SLEEPING；WAKE SLEEPING→RUNNABLE（普通唤醒或 kill，reason 区分）；EXIT RUNNING→ZOMBIE。没有重复 READY 或虚构的停止状态转换。只在真实 sleep() 改状态时记录 SLEEP。

## 缓冲区和接口

最大 8192 条，clear 时可选 1–8192 的逻辑容量；满后丢弃新事件，dropped 与 attempted 继续增加，不覆盖旧事件。正常数据必须 dropped=0 且 attempted=count。故意溢出测试应正确报告“不完整”，不能加入正常结果。

接口定义在 kernel/trace.h，共享固定结构：

- `int trace_ctl(int operation, int capacity)`：CLEAR=0、START=1、STOP=2。CLEAR 仅在停止时允许；START 必须先 CLEAR，不能重复；STOP 对拥有者幂等。
- `int trace_info(struct trace_info *)`：拥有者读取版本、容量、数量、丢失、attempted、session、拥有者、enabled、起止硬件计数。
- `int trace_read(struct trace_event *, int offset, int count)`：仅停止后拥有者可读，每批最多 8 条；非消耗读取，返回条数；offset 在 0..记录数，count 在 0..8；非法地址/参数返回 -1。

三个 syscall 编号紧接原版 22 之后。会话由 PID 拥有，其他进程不能控制或读取。拥有者退出时自动停止并释放所有权；下一进程可 clear 新 session，不继承旧 session 的身份。用于教学环境，不提供跨用户权限体系。

锁顺序 p.lock→trace.lock，trace 锁持有时不获取其他锁、不 copyout。读取先将固定小批量复制到内核栈，释放 trace 锁后 copyout；失败不消耗记录。所有权保证同一读者无并发用户线程修改会话。无新锁跨越 sched/swtch。禁用时快速检查 enabled，实际写入在锁内复核 session。

## 导出和验收

`tracebench CAPACITY COMMAND [ARGS...]` 启动会话、fork/exec 命令、wait、stop、分批导出 CSV/元数据。丢失或子进程失败返回失败且保留数据。控制器属于观察边界，启动/结束期间自身轨迹不完整属于明确范围；其新建后代必须创建到退出完整。

`tracecase` 为可人工核对的 fork→pause→exit→wait 小样例；`tracetest` 覆盖接口错误、会话生命周期、跨进程访问、拥有者死亡清理和溢出。

宿主只做本阶段必要的格式、序号、时间单调、状态连接、子进程完整生命周期和溢出验证，不计算 Phase 3 指标。使用小样例和原有三类负载各重复三次；单独故意溢出测试。完整 usertests 分别在 tracing 默认关闭和持续启用的条件下检查。产出位于 phase/phase2/，每次运行独立保存源码与元数据。
