# 小样例人工核对

实际运行：`20261117T005258Z-0f98b0cb`。命令：`tracebench 8192 tracecase`。
控制器 PID=8，目标 tracecase PID=9，其子进程 PID=10。
完整数据见 [pilot.csv](pilot.csv)，结构校验见 [pilot-validation.json](pilot-validation.json)。

核对源码 user/tracecase.c：fork 子进程 → 子进程 pause(2) → 子进程 exit(0) → 父进程 wait 返回并退出。

| sequence | tick | 子进程事件 | 状态变化 | 核对 |
| --- | --- | --- | --- | --- |
| 17 | 12 | CREATE | UNUSED → USED | 成功 fork 的逻辑创建点 |
| 18 | 12 | READY | USED → RUNNABLE | 首次可被调度 |
| 20 | 12 | RUN | RUNNABLE → RUNNING | 获选运行 |
| 21 | 12 | SLEEP | RUNNING → SLEEPING | 真实进入睡眠 |
| 22 | 13 | WAKE | SLEEPING → RUNNABLE | 被唤醒，但尚未运行 |
| 23 | 13 | RUN | RUNNABLE → RUNNING | 获选运行 |
| 24 | 13 | SLEEP | RUNNING → SLEEPING | 真实进入睡眠 |
| 25 | 14 | WAKE | SLEEPING → RUNNABLE | 被唤醒，但尚未运行 |
| 26 | 14 | RUN | RUNNABLE → RUNNING | 获选运行 |
| 28 | 14 | EXIT | RUNNING → ZOMBIE | 进入僵尸状态 |

核对结果：父子身份与命令输出一致，创建到退出的状态连续。pause(2) 在本版 xv6 中可以逐 tick 唤醒、重新检查再睡眠，因此看到两次 SLEEP/WAKE 符合实现。目标父进程在等待期间睡眠，子进程退出前唤醒父进程；父进程之后才获得 CPU，不能把 WAKE 当作 RUN。

控制器只有 ATTACH 边界，没有伪造 CREATE/EXIT。exec、等待与终端输出也可能引起内核睡眠；不能把所有 SLEEP 都归为显式 pause。
