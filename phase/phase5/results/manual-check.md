# Manual Checks of the Prespecified First Round

Batch `20261118T225119Z-3758ce93`. All values come directly from the corresponding trial CSVs and metrics. The round was chosen before the results were available.

## CPU Priorities

Worker PIDs 5, 6, and 7 correspond to indexes 0, 1, and 2 and priorities 4, 16, and 28, respectively. Their EXIT events occurred at sequences 56, 71, and 88, following the expected 4→16→28 order. PID 4 is the command process and is excluded from worker means. [009-cpu-1-PRIORITY](trials/009-cpu-1-PRIORITY/trace.csv)

PID 7 was RUNNABLE from WAKE at sequence 42 to RUN at sequence 74, from 3,639,527 to 13,963,622 on the trace time counter. The interval was 10,324,095 raw CSR counts and 10 ticks. It began with a gate wakeup, so it measures the delay after a gate release. Pure I/O response would require a separate measurement.

## Finite Pressure Workload

PID 5 had priority 0, and PID 6 had priority 31. Sequence 40 recorded TIMER PREEMPT for PID 5 at time 4,144,779. Sequence 41 recorded RUN for the same PID at time 4,145,169. PID 6 was already RUNNABLE, and the higher-priority PID was still selected after timer preemption. [006-pressure-1-PRIORITY](trials/006-pressure-1-PRIORITY/trace.csv)

PID 6's longest continuous ready wait spanned sequences 37→70 and time counts 3,756,441→16,252,485, a difference of 12,496,044 counts and 13 ticks. It eventually exited at sequence 96. The wait was finite in this workload. Starvation under sustained high-priority work requires a separate test.

## Mixed Workload and Equal Priorities

PIDs 5 and 6 had priority 4 and roles `cpu` and `sleep`. PIDs 7 and 8 had priority 24 and the same respective roles. PID 8's ready wait from sequence 49 to 120 was 12,136,945 counts, visible as a long orange segment in the timeline. [008-mixed-1-PRIORITY worker data](trials/008-mixed-1-PRIORITY/workers.json) · [Timeline](mixed-PRIORITY-timeline.png)

The equal-priority trace had 15 round-robin tie checks, 15 timer PREEMPT events, and zero priority violations. The audit recalculates the rule and identity checks across all 60 runs. [002-equal-1-PRIORITY rule checks](trials/002-equal-1-PRIORITY/rules.json) · [Audit](audit.json)

The following command updates only `audit.json` using the existing captures and requires no QEMU run.

```sh
python3 phase/phase5/results/post-capture-audit.py "$PWD" phase/phase5/results
```

The source bundle and its hashes were frozen before capture. The manual checks, audit script, and report were produced afterward. The archived files are covered separately by `artifact-sha256.json`.
