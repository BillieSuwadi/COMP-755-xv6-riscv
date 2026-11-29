# Phase 4 规则证据核对

两种策略均使用 schema2；字段头相同，policy 与 priority 是实际值。以下样例取每场景第一次重复；完整数据和规则计数见各策略目录。

## 默认、范围、继承与 exec

RR/PRIORITY 的 api-tests.log 中都有 SCHEDTEST_OK；实际 C 测试检查默认16、非法-1/32不修改、0/31边界、setpriority返回旧值、fork继承7、父进程随后改15不影响子进程、子进程exec仍为7。构建切换文件另证明同一对象目录 RR→PRIORITY→RR，而非只检查命令文字。

## 不同优先级 CPU 任务

| 策略 | PID | 配置/报告/轨迹优先级 | 周转（原始计数） | 就绪等待（原始计数） | 最大单次就绪等待 |
| --- | --- | --- | --- | --- | --- |
| RR | 5 | 4 | 15250357 | 10031504 | 2004592 |
| RR | 6 | 16 | 15422120 | 10228015 | 2004274 |
| RR | 7 | 28 | 15585926 | 10403099 | 2004232 |
| PRIORITY | 5 | 4 | 5332071 | 10354 | 6645 |
| PRIORITY | 6 | 16 | 10532781 | 5324432 | 5312674 |
| PRIORITY | 7 | 28 | 15776229 | 10528734 | 10517053 |

每份 *-priorities.json 同时核对出生继承16、唯一设置事件（非16时）和EXIT时值；不是只核对一份配置文件。PRIORITY 的 cpu 任务按4→16→28完成；RR即使保存这些值，仍有忽略更高优先级候选的选择记录，符合其基线语义。

## 同级轮转

- RR 第一次 equal：检查 15 次受控轮转，timer PREEMPT 16 次；priority violations=0。
- PRIORITY 第一次 equal：检查 15 次受控轮转，timer PREEMPT 16 次；priority violations=0。

轮转核对只在前一worker被timer抢占、候选均为同级worker且控制器/父进程没有就绪时进行，按创建index对应的进程表循环顺序选择，不把普通sleep唤醒硬算成轮转。

## timer抢占后仍可选同一个高优先级进程

pressure-1 中 sequence=40：PID 5、priority=0，RUNNING→RUNNABLE、reason=TIMER；随后 sequence=41 再次 RUN 同一PID。说明timer抢占和调度确实发生，但严格优先级可继续选择最高者。不能把一次PREEMPT直接理解为换成另一PID。

## 有限压力与低优先级长等待

- RR，低优先级31，PID 6：max_ready_wait=1002306，long_ready_wait=False，最终完成。
- PRIORITY，低优先级31，PID 6：max_ready_wait=12530090，long_ready_wait=True，最终完成。

这些有限工作最终都会结束，所以显示的是低优先级被推迟及饥饿风险，不是无限饥饿的实验证明。若始终有更高优先级就绪且无aging，算法规则本身不保证低优先级进展。

## 唤醒后的下一次调度

mixed-1 的 sequence=46：priority=4 的 PID 5 被唤醒，此时观察到运行中的PID 4 priority=16。下一次RUN sequence=51 选择PID 5 priority=4，符合下一调度点优先选高者。并非宣称任意唤醒均立即yield。
