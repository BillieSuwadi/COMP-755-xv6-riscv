# Manual Verification of the Small Example

Run `20261117T005258Z-0f98b0cb` executed `tracebench 8192 tracecase`.
The controller had PID 8, the target `tracecase` had PID 9, and its child had PID 10.
The full trace and structural validation are available in [pilot.csv](pilot.csv) and [pilot-validation.json](pilot-validation.json).

The source `user/tracecase.c` forks a child, the child calls `pause(2)` then `exit(0)`, and the parent's `wait` returns before the parent exits.

| sequence | tick | Child event | State change | Verification |
| --- | --- | --- | --- | --- |
| 17 | 12 | CREATE | UNUSED → USED | Logical creation point of the successful fork |
| 18 | 12 | READY | USED → RUNNABLE | First becomes eligible to run |
| 20 | 12 | RUN | RUNNABLE → RUNNING | Selected to run |
| 21 | 12 | SLEEP | RUNNING → SLEEPING | Enters sleep |
| 22 | 13 | WAKE | SLEEPING → RUNNABLE | Wakes and becomes eligible to run |
| 23 | 13 | RUN | RUNNABLE → RUNNING | Selected to run |
| 24 | 13 | SLEEP | RUNNING → SLEEPING | Enters sleep |
| 25 | 14 | WAKE | SLEEPING → RUNNABLE | Wakes and becomes eligible to run |
| 26 | 14 | RUN | RUNNABLE → RUNNING | Selected to run |
| 28 | 14 | EXIT | RUNNING → ZOMBIE | Enters the zombie state |

The parent and child identities match the command output, and the states form a continuous chain from creation to exit. In this version of xv6, `pause(2)` can wake on each tick, recheck its condition, and sleep again. The two SLEEP/WAKE pairs match that behavior. The target parent sleeps in `wait`, and the child wakes it before exiting. The parent receives CPU time later, as shown by its separate RUN event.

ATTACH is the controller's only boundary marker. Its trace has no fabricated CREATE or EXIT. Kernel sleeps can also occur during exec, waiting, or terminal output, so explicit calls to `pause` account for only some SLEEP events.
