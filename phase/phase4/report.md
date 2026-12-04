# Phase 4 Experiment and Acceptance Report

[Tasks and rules](README.md) · [Design](design.md) · [Full comparison](results/comparison.csv) · [Process metrics](results/process_metrics.csv) · [Scheduling evidence](results/manual-check.md)

Verification took place on November 16, 2026, US Eastern time. The run IDs use UTC and are dated November 17, 2026.

## Outcome

Phase 4 completed its `CPUS=1` scope. It retained round-robin (RR) and added static priority scheduling, its interfaces, and inheritance rules. The comparison used the same source, workload parameters, priority vectors, and schema 2 tracing for both policies. Five scenarios and three repetitions per policy yielded 30 complete traces, 120 complete targets, and 90 worker observations, with zero dropped records. The full upstream xv6 user tests revealed no new regressions.

The results cover functional verification and an initial comparison. Formal multi-CPU testing and statistical significance are outside the Phase 4 acceptance scope. Phase 5 calls for additional evidence before drawing broader performance conclusions.

## Implemented Rules

- Priorities range from 0 to 31, favor lower numbers, and default to 16. Invalid values are rejected. A process can set its own priority and receives the previous value.
- fork inherits the parent's current value, and exec preserves it. Existing children keep their values after later changes by the parent.
- PRIORITY chooses the RUNNABLE process with the smallest priority value and rotates among equals with a circular cursor. RR keeps the original process table scan and ignores priority ordering.
- Timer preemption remains in effect. New readiness, wakeup, and changes to the running process's priority apply at the next scheduling point.
- With static priorities and no aging, a low-priority process can starve while higher-priority processes stay runnable. The finite pressure workload demonstrates delay and starvation risk.
- The Make parameter `SCHED_POLICY` selects either policy from the same source. Rebuilds and runtime queries verified RR → PRIORITY → RR.

## Data and Versions

The final matrix ran as `20261117T021924Z-aa4d0697`. The regression ran as `20261117T021053Z-856016fe`.

```sh
python3 phase/phase4/scripts/run.py
python3 phase/phase4/scripts/run.py --upstream-tests
```

The final matrix includes the priority cross-check and explicit RR entry-point selection added after independent review. SHA-256 hashes for the kernel, user program, and `Makefile` sources used in the regression match the final matrix file by file. Subsequent improvements were confined to host validation.

Both policies were built separately from the same frozen source, and each workload started a fresh QEMU instance. New runs keep their own results and preserve the curated data. The run metadata lists the source, tool versions, builds, and status. [Run metadata](results/metadata.json)

The source archive contains the exact final source and host scripts, with checksums in the bundle manifest. The buildable native source before the changes is in `pre-phase4-source.tar.gz`. The archives capture uncommitted work as well as source represented by HEAD. Historical Phase 1–3 data was preserved. [Tested source](results/tested-source.tar.gz) · [Source bundle manifest](results/source-bundle.json)

## Matched-Workload Results

Means in the table summarize workers across the three repetitions. The time unit is **millions of raw CSR counts**. Longest waits are the maximum single ready wait among all workers in the three repetitions. The per-repetition values are in `comparison.csv`, and the PID-level results are in `process_metrics.csv`. Shares, Jain's index, throughput, and context switch edges follow the Phase 3 definitions.

| Scenario | RR mean wait | PRIORITY mean wait | RR mean turnaround | PRIORITY mean turnaround | RR longest wait | PRIORITY longest wait |
| --- | --- | --- | --- | --- | --- | --- |
| equal | 10.167614 | 10.223677 | 15.311859 | 15.441935 | 2.004717 | 2.004966 |
| cpu | 10.224884 | 5.241347 | 15.415919 | 10.469185 | 2.005081 | 10.517053 |
| sleep | 0.107757 | 0.120936 | 19.593280 | 19.616128 | 0.019985 | 0.019868 |
| mixed | 9.019808 | 6.016455 | 27.673148 | 27.530899 | 1.589690 | 11.940216 |
| pressure | 12.564202 | 6.326818 | 25.311237 | 18.923430 | 1.003551 | 12.696798 |

- Both policies demonstrated equal-priority rotation in `equal`. The measured values are close and summarize behavior at the workload level.
- In `cpu`, the higher-priority workers finished earlier. Mean wait and turnaround fell, and the lowest-priority worker's longest continuous wait rose substantially.
- Most of the `sleep` workload was spent sleeping. The small difference in ready waits is specific to this workload.
- The `mixed` timelines show service for higher-priority processes and delays for lower-priority processes.
- In `pressure`, the priority-31 worker finished its finite work under both policies and experienced a longer single wait under PRIORITY. The result demonstrates a risk of static priority scheduling. Indefinite starvation remains unverified in this experiment.

The long wait threshold is 2,000,000 raw counts. In the CPU scenario, the alert count can fall while the longest waits grow. Both measurements matter when assessing fairness. Jain's index can approach 1 when all workers finish the same fixed work, so the index alone cannot establish fairness during execution.

Lifecycle response runs from CREATE to the first RUN. Workers often run for the first time before they set their priority. The ready ACK barrier ensures all priorities are set before computation begins, and lifecycle metrics include configuration and startup overhead.

## Scheduling Evidence

Each normal trace was revalidated for sequence, monotonicity in both time domains, state transitions, exclusive execution on a single CPU, complete PID sets, worker indexes and roles, expected computation check values, agreement among configured, reported, and traced priorities, and selection of the highest-priority candidate in each observed set. A violation fails the run and excludes the data from the comparison.

- PRIORITY registered zero violations across all normal selection checks. RR recorded selections that correctly ignored higher priorities.
- Each `equal` repetition had at least three checks of actual equal-priority rotation, including timer PREEMPT events.
- PRIORITY workers in `cpu` exited in priority order 4 → 16 → 28.
- The pressure example captures reselection of the same high-priority PID after timer preemption and a long ready wait for the low-priority process.
- The mixed workload includes a higher-priority process waking up and being selected at the next scheduling point.

Each policy directory retains raw command output, CSV and metadata, validation, priorities, rules, and metrics JSON. The manual checks show the PIDs and sequence numbers and, along with `process_metrics.csv`, map timeline PIDs to priorities. [Manual checks](results/manual-check.md)

## Timelines

| Scenario | RR | PRIORITY |
| --- | --- | --- |
| Equal-priority rotation | [PNG](results/RR/equal-1-timeline.png) | [PNG](results/PRIORITY/equal-1-timeline.png) |
| CPU at different priorities | [PNG](results/RR/cpu-1-timeline.png) | [PNG](results/PRIORITY/cpu-1-timeline.png) |
| Sleep | [PNG](results/RR/sleep-1-timeline.png) | [PNG](results/PRIORITY/sleep-1-timeline.png) |
| Mixed | [PNG](results/RR/mixed-1-timeline.png) | [PNG](results/PRIORITY/mixed-1-timeline.png) |
| Finite pressure | [PNG](results/RR/pressure-1-timeline.png) | [PNG](results/PRIORITY/pressure-1-timeline.png) |

Exportable SVG files are in the same directories. Green is RUNNING, orange is RUNNABLE, gray is SLEEPING, and blue is USED. The plots exclude the controller and label the command process separately. The horizontal axis scales raw counts by one million for readability.

## Regression and Tests

- RR with tracing disabled passed all 75 `usertests`, printed `ALL TESTS PASSED`, and exited with status 0.
- PRIORITY with tracing disabled passed all 75 `usertests`.
- PRIORITY with tracing enabled passed all 75 tests with `child_status=0`. The buffer dropped 265583 records as expected, with `complete=0`. This run counts as functional regression evidence only.
- All 39 host tests passed, including the previous 33 and six Phase 4 tests. Existing Phase 1 and 2 integration tests deliberately inherited `SCHED_POLICY=PRIORITY` to verify that RR-only entry points preserve their policy labels.

The regression run retains the full original output with tracing enabled. The summary omits only the incomplete CSV prefix and records the original SHA-256. The relocation map archives where the old upstream regression logs moved, the original metadata was preserved, and the new entry point uses corrected log references. [RR upstream log](results/regression/RR-usertests.log) · [PRIORITY upstream log](results/regression/PRIORITY-usertests.log) · [Tracing-enabled summary](results/regression/PRIORITY-enabled-summary.log) · [Regression metadata](results/regression-metadata.json) · [Host test log](results/host-tests.log)

Independent review identified two P2 issues that were fixed. Configured and reported priorities are now cross-checked against the trace, and RR-only entry points select RR explicitly. The validator also rejects a PRIORITY event that leaves the priority unchanged. The corresponding negative tests failed before the fixes and passed afterward. Follow-up review found no remaining material issues.

## Limitations and Next Steps

- Acceptance covers `CPUS=1`. Strict priority ordering across CPUs remains unverified.
- Static priorities can keep lower-priority work waiting when higher-priority work stays runnable. Starvation prevention is outside the implemented rules.
- Runtime measures intervals between trace hooks and includes kernel time and observation error. Candidate validation covers the observed population only.
- Host validation ran concurrently with collection, and each group has three repetitions. The data supports an initial comparison, with statistical significance and broader performance conclusions outside its scope.
- Phase 5 calls for controlling host interference, standardizing measurement windows, collecting at least five repetitions, and reporting individual values and ranges before formal comparison.
- The original linker RWX LOAD warning and the Phase 0 single-CPU tracing crash limitation remain open. Phase 4 introduced no unexplained upstream regressions.
- The original Phase 4 work preserved existing user files and staged changes and ended without a commit or push.
