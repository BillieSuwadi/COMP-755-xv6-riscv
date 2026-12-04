# Hand Calculations and the Real Pilot Trace

The synthetic fixtures use `time` and `ticks` values chosen for hand calculations. The pilot below uses QEMU measurements. [Literal expectations](../fixtures/expected.json) · [Check-by-check results](handchecks.csv)

## Hand-Calculated Process with Waiting, Preemption, and Sleep

CREATE is 2 and READY is 3. RUNNING spans [5,8), [12,15), and [22,26). RUNNABLE spans [3,5), [8,12), and [20,22). SLEEPING spans [15,20).

- `setup` = 3−2 = 1.
- `response` = 5−2 = 3. The first ready wait starts at READY and equals 5−3 = 2.
- `waiting` = 2+4+2 = 8.
- Observed `runtime` = 3+3+4 = 10.
- `sleeping` = 20−15 = 5.
- `turnaround` = 26−2 = 24 = 1+8+10+5.
- Three dispatches and three deschedules give six scheduler context switch edges. One deschedule is a timer preemption.

For this fixture, ticks = floor(time/10). Summing durations in ticks gives `turnaround_ticks=2`, `waiting_ticks=1`, `sleeping_ticks=1`, and `runtime_ticks=0`. Keep raw `time` and `ticks` in their own units.

## Two Overlapping Processes

The two workers have observed runtimes of 6 and 4, ready waits of 4 and 2, and initial responses of 0 and 2. Their shares are 60% and 40%. Jain's index is 100/(2×52) = 25/26. The window [2,12) has duration 10, giving throughput of 2/10 = 0.2 workers per raw `time` unit.

If the first process is the only worker and the second is a command or helper process, the first process has a worker share of 100% and a target share of 60%. Each figure uses its own denominator.

## Real Pilot Cross-Check

The actual pilot child, PID 10, has `setup=13`, `waiting=1451`, `runtime=2129`, and `sleeping=1787995`.

These components sum to 1791588, matching `turnaround=1791588`. Response is `response=409`. All values are raw CSR counts. The corresponding `runtime_ticks=0` shows that execution within one tick can register zero duration in tick metrics.

The controller has neither CREATE nor EXIT, so it is excluded from all complete lifecycle calculations. [Pilot trace](inputs/pilot.csv) · [Pilot metadata](inputs/pilot-meta.json)
