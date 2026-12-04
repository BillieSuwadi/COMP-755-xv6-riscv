# Phase 4 Scheduling Evidence

Both policies use schema 2, with identical column headers and actual policy and priority values. The examples below come from the first repetition of each scenario. The policy directories contain the complete data and rule-check counts.

## Default, Range, Inheritance, and Exec

The RR and PRIORITY `api-tests.log` files both contain `SCHEDTEST_OK`. The C tests check the default of 16, preservation of the current value on invalid inputs -1 and 32, the valid endpoints 0 and 31, the previous value returned by `setpriority`, inheritance of 7 at fork, preservation of the child's value when the parent later changes its own to 15, and a value of 7 after the child's exec. The build-switching records demonstrate RR → PRIORITY → RR in the same object directory.

## CPU Work at Different Priorities

| Policy | PID | Configured, reported, and traced priority | Turnaround (raw counts) | Ready wait (raw counts) | Longest single ready wait |
| --- | --- | --- | --- | --- | --- |
| RR | 5 | 4 | 15250357 | 10031504 | 2004592 |
| RR | 6 | 16 | 15422120 | 10228015 | 2004274 |
| RR | 7 | 28 | 15585926 | 10403099 | 2004232 |
| PRIORITY | 5 | 4 | 5332071 | 10354 | 6645 |
| PRIORITY | 6 | 16 | 10532781 | 5324432 | 5312674 |
| PRIORITY | 7 | 28 | 15776229 | 10528734 | 10517053 |

Each `*-priorities.json` verifies inherited priority 16 at creation, a single priority-setting event when the configured value differs from 16, and the value at EXIT. The PRIORITY CPU workers finished in priority order 4 → 16 → 28. RR retained the configured values and recorded selections that ignored higher-priority candidates, as expected for baseline RR.

## Equal-Priority Rotation

- First RR `equal` run checked 15 controlled rotations and recorded 16 timer PREEMPT events and zero priority violations.
- First PRIORITY `equal` run checked 15 controlled rotations and recorded 16 timer PREEMPT events and zero priority violations.

Rotation checks require timer preemption of the preceding worker, a candidate set made up of equal-priority workers, and both controller and parent outside the ready set. The checks use the circular process table order corresponding to worker creation indexes and exclude ordinary sleep wakeups.

## Timer Preemption Can Reselect the Same High-Priority Process

In `pressure-1` at `sequence=40`, PID 5 with `priority=0` moves from RUNNING to RUNNABLE with `reason=TIMER`. The following event at `sequence=41` is RUN for the same PID. This shows timer preemption followed by an actual scheduling decision that selects the highest-priority process again. The PREEMPT count includes events like this where the PID stays the same.

## Finite Pressure and Long Low-Priority Waits

- RR, low-priority PID 6 with priority 31, finished with `max_ready_wait=1002306` and `long_ready_wait=False`.
- PRIORITY, low-priority PID 6 with priority 31, finished with `max_ready_wait=12530090` and `long_ready_wait=True`.

Both finite workloads completed, demonstrating low-priority delay and starvation risk. If higher-priority processes remain runnable indefinitely, the static scheduler lacks a guarantee of progress for lower-priority processes.

## The Next Scheduling Decision After Wakeup

In `mixed-1` at `sequence=46`, PID 5 with `priority=4` wakes while PID 4 with `priority=16` is running. The next RUN, at `sequence=51`, selects PID 5 with `priority=4`. This follows the rule that higher-priority work is favored at the next scheduling point.
