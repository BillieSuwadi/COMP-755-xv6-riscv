# Phase 3 Experiment and Acceptance Report

[Tasks and instructions](README.md) · [Metric definitions](design.md) · [RR results](results/rr-overview.csv) · [Hand calculations](results/manual-check.md)

Verification took place on November 16, 2026, US Eastern time. The run IDs use UTC and are dated November 17, 2026.

## Outcome

Phase 3 completed strict input validation, state interval reconstruction, metrics calculation, hand verification, and the first round-robin (RR) table and timelines within the agreed scope of `CPUS=1`, RR, and trace schema 1. The kernel, user programs, `Makefile`, and scheduling algorithm remained intact. Phase 4 could proceed to priority rule design.

- The archive contained 10 complete traces and metrics for 41 complete target processes, including 31 worker observations (one pilot worker and 30 across three workloads).
- The new capture produced another 10 complete traces and metrics for 41 complete targets. Each set was analyzed as a separate experiment.
- Each analysis ran three hand-calculated fixtures and checked 41 independent expected values. All checks passed.
- Both analyses rejected intentional overflow. Regression tests cover invalid formats, missing processes, and failed publication.
- All 33 automated tests passed, including 18 new Phase 3 tests and 15 existing tests, among them real QEMU integration.

## Inputs and Reproduction

The archived data analysis ran as `20261117T014435Z-2ce6842e`. The new capture ran as `20261117T012102Z-bc08ddbf`, and its analysis ran as `20261117T014435Z-d61a4e36`.

Replace `PHASE_2_RUN_DIRECTORY` with the directory printed by the Phase 2 command.

```sh
python3 phase/phase3/scripts/run.py
python3 phase/phase2/scripts/run.py --output-root phase/phase3/runs/fresh-traces
python3 phase/phase3/scripts/run.py --input-root PHASE_2_RUN_DIRECTORY
```

The curated archive analysis is in `results/`, and the new capture analysis is in `results/fresh/`. Both retain copies of the actual inputs, source metadata and configuration, SHA-256 hashes for each CSV, trace metadata file, and independent identity list, analyzer SHA-256 hashes, and Python and Matplotlib versions. The analyzer reconstructs the transition chain and verifies the worker set for each run, including runs previously marked `passed`.

## RR Baseline Results

The table summarizes workers across three repetitions. The command process is reported separately, and the controller is excluded. Time columns show **millions of raw CSR counts**. The per-run values, variation across repetitions, and tick metrics are available alongside the per-process results. [Experiment summary](results/experiment_summary.csv) · [Process metrics](results/process_metrics.csv)

| Workload | Mean initial response | Mean ready wait | Mean observed runtime | Mean sleep | Mean Jain's index (time) | Long wait alerts / worker observations |
| --- | --- | --- | --- | --- | --- | --- |
| cpu | 0.699371 | 10.244364 | 5.203864 | 0.000000 | 0.999837 | 9/9 |
| sleep | 0.014036 | 0.097707 | 0.076671 | 19.488349 | 0.996585 | 0/9 |
| mixed | 0.769026 | 8.752858 | 5.382783 | 13.292129 | 0.997894 | 0/12 |

CPU-bound processes take turns running and spend measurable time ready to run. The sleep workload spends most of its lifetime in SLEEPING, which is accounted for separately from ready wait. The mixed workload exhibits both behaviors. The workloads use different configurations, and the table covers only one scheduler.

The default long wait threshold is 2,000,000 raw `time` counts. Each alert means a worker's longest ready wait reached the threshold, and all workers in the CPU group completed. Jain's index near 1 describes accumulated runtime across complete lifecycles. Workers that each complete the same fixed work may naturally produce a value near 1, so the index alone cannot establish fairness during execution. The tables retain thresholds, PIDs, dispatch and deschedule counts, and population denominators.

## Timelines

- CPU timeline. [PNG](results/cpu-1-timeline.png) · [SVG](results/cpu-1-timeline.svg)
- Sleep timeline. [PNG](results/sleep-1-timeline.png) · [SVG](results/sleep-1-timeline.svg)
- Mixed timeline. [PNG](results/mixed-1-timeline.png) · [SVG](results/mixed-1-timeline.svg)
- Pilot timeline. [PNG](results/pilot-timeline.png) · [SVG](results/pilot-timeline.svg)

Green is RUNNING, orange is RUNNABLE, gray is SLEEPING, and blue is USED. The horizontal axis shows hardware counts since the session began, divided by one million. The plots label the command process and workers separately and omit the controller from complete lifecycles. [Raw intervals](results/intervals.csv)

## Correctness and Rejection Paths

The manual checks distinguish setup, the first ready wait, total ready wait, and response. Each complete process is checked against `turnaround = setup + waiting + runtime + sleeping` in both time units. [Hand calculations](results/manual-check.md)

Coverage includes immediate and delayed runs, preemption and resumption, sleep and wakeup, overlapping processes, equal-tick intervals, zero durations, and zero denominators. A zero denominator returns `null` so output stays free of NaN and Infinity. The controller has only an ATTACH event and is excluded from arrival and completion metrics.

Input validation rejects overflow, missing sequence numbers or EXIT events, entirely missing workers, incorrect identities or parent-child relationships, invalid states or timestamps, malformed columns, duplicate JSON keys, nonstandard non-finite numbers, embedded CSV end markers, trailing garbage, and unclosed quotes at EOF. A failed analysis preserves inputs and diagnostics. The analyzer publishes tables, JSON, and plots only after generation succeeds, which also prevents metrics tables from surviving a late plotting failure. [Rejection evidence](results/rejections.json)

Independent code review led to fixes for CSV truncation at the end marker and premature publication on late failure, and stricter CSV quote handling. The corresponding regression tests reproduced the failures before the fixes. Follow-up review found no remaining material issues.

## Verification Scope and Known Limitations

- Hardware counts measure between trace hooks and include both user and kernel time. The statistical population is limited to the experiment's process subtree.
- The context switch count covers edges between the process and scheduler, including when the scheduler selects the same PID again. PREEMPT is reported separately from PID changes.
- A trace lifecycle starts at logical CREATE before a successful fork publishes the child and ends at ZOMBIE. Phase 1 uses a separate interval from the start token through collection.
- Throughput uses the original count units, and CPU shares apply to the observed process population. System utilization and idle state during unobserved intervals are outside the measurements.
- The three repetitions support phase validation. Formal cross-policy analysis was deferred to Phases 4–5. Multi-CPU and LLM work fell outside this phase.
- The full 75-test upstream suite was last run in Phase 2. Phase 3 kept the native source intact and verified its SHA-256 hashes file by file against that regression version. The full new host suite reran the existing real QEMU integration tests, and fresh collection verified the Phase 2 API, pilot, workloads, and overflow handling again. [Native-source check](results/native-source-check.json)
- The Phase 0 single-CPU tracing crash limitation remains open. The original Phase 3 work preserved the user's existing and staged files and ended without a commit or push.

The next phase specifies the priority range and ordering, default, inheritance, round-robin tie handling, preemption, and starvation rules before implementing them and comparing policies with the same metrics.
