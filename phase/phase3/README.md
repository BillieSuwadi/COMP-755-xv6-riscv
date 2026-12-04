# Phase 3: Scheduling Metrics in Python

Phase 3 converts complete Phase 2 scheduling traces into verifiable process metrics, experiment tables, and baseline round-robin (RR) timelines. Changes in this phase are limited to host tools and phase materials. The kernel, user programs, and scheduling algorithm are preserved. [Metric definitions](design.md) · [Acceptance report](report.md)

The report and `results/` preserve the Phase 3 evidence. Phase 4 extends the kernel and introduces trace schema 2. Shared tools still read the old data, and this entry point remains limited to RR. The archived source and analyzer hashes apply to the versions used in Phase 3. [Phase 4 comparison](../phase4/README.md)

## Tasks and Acceptance Criteria

- [x] Revalidate the CSV, metadata and end-of-trace JSON, source run configuration, and independent PID list.
- [x] Reject overflows, missing sequence numbers, missing EXIT events or entire workers, invalid states, backward timestamps, malformed columns, duplicate JSON keys, non-finite numbers, and broken CSV quoting.
- [x] Reconstruct USED, RUNNABLE, RUNNING, and SLEEPING intervals in both `time` and `ticks`.
- [x] Calculate response, turnaround, direct ready wait, observed runtime, sleep, setup, dispatches, and context switch edges.
- [x] Calculate worker shares, Jain's index, worker-window throughput, and configurable long ready wait alerts.
- [x] Create hand-calculated fixtures and literal expected values for immediate and delayed execution, preemption, sleep, overlapping processes, and zero-duration intervals.
- [x] Evaluate archived and newly captured real traces, and verify rejection of malformed data and intentional overflow.
- [x] Generate the first RR results table and PNG/SVG state timelines with Matplotlib.
- [x] Run the full test suite, complete an independent review, and archive the results in the report.

Acceptance requires agreement with the hand calculations, the partition identity for every complete process in both time units, acceptance of valid real traces, and suppression of metrics for invalid data. It also requires explicit documentation of the controller boundary, units, process populations, and limitations.

## How to Run

From the repository root, run the commands below. Replace `YOUR_RUN_ID` with the ID of the Phase 2 run to analyze.

```sh
# Analyze the curated Phase 2 traces without starting QEMU
python3 phase/phase3/scripts/run.py

# Analyze a specific Phase 2 run
python3 phase/phase3/scripts/run.py --input-root phase/phase2/runs/YOUR_RUN_ID

# Configure the process population, repetitions, long ready wait threshold, and plotting
python3 phase/phase3/scripts/run.py --config phase/phase3/configs/suite.json

# Run all automated tests, including the existing real QEMU integration tests
python3 -m unittest discover -s tests -v
```

Standalone analysis uses Python and Matplotlib. Plotting is enabled by default, and `plot_timelines=false` limits dependencies to the standard library. The required packages were already installed on the host. pandas, Conda, and an LLM SDK are unnecessary. The full test suite also requires the xv6 toolchain and QEMU.

For fresh traces, run Phase 2 first. Replace `PHASE_2_RUN_DIRECTORY` with the directory it prints.

```sh
python3 phase/phase2/scripts/run.py
python3 phase/phase3/scripts/run.py --input-root PHASE_2_RUN_DIRECTORY
```

Phase 3 analyzes supplied traces. Collection is a separate Phase 2 operation. The input directory must contain the Phase 2 `metadata.json`, `config.json`, the CSV, metadata, and validation files for each trace, and the overflow files used to verify rejection.

## Reading the Metrics

Each complete target process has one row. `role=command` identifies the workload parent, and `role=worker` identifies the population used for worker statistics. The pilot child is also treated as a worker for the small verification example. The controller has only an ATTACH boundary and is excluded.

| Metric | Definition |
| --- | --- |
| arrival | CREATE, the logical creation point before a successful fork publishes the child |
| response | First RUN − CREATE |
| turnaround | EXIT − CREATE |
| setup | Sum of USED intervals |
| waiting | Sum of RUNNABLE intervals |
| runtime | Sum of RUNNING intervals, measured between hooks and including user time, kernel time, and tracing error |
| sleeping | Sum of SLEEPING intervals, accounted for separately from ready wait |
| max_ready_wait | Longest single ready wait |
| dispatch_count | Number of RUN events, when the scheduler transfers control to the process |
| deschedule_count | Number of PREEMPT + SLEEP + EXIT events, when control returns to the scheduler |
| scheduler_context_switch_edges | Sum of dispatches and deschedules. A dispatch can select the same PID again, so the count includes more than PID changes. |
| preempt_count | Number of timer-driven PREEMPT events, reported separately |

The suffixes `_time` and `_ticks` identify the two units. `time` contains **raw RISC-V time CSR counts**. `ticks` contains coarse uptime counts. An interval within a single tick can have a zero tick duration and a positive hardware count duration. Plots scale hardware counts by one million for readability, keeping counts as the unit.

For each complete process, the analyzer checks `turnaround = setup + waiting + runtime + sleeping`. Calculate waiting from RUNNABLE intervals because turnaround minus runtime also includes sleep and setup. Phase 1 measures a separate interval from the start token through the end of collection.

## Shares, Fairness, and Alerts

- `worker_share_pct` divides cumulative observed runtime among workers in one trace. `target_share_pct` also includes the command process. Both denominators are limited to traced processes.
- `worker_jain_time/ticks` reports Jain's index for the same worker population. A zero denominator produces an empty CSV cell or JSON `null`.
- When all processes complete equal amounts of fixed work, Jain's index may naturally approach 1. The statistic summarizes accumulated runtime over complete lifecycles and cannot establish fairness during execution or the absence of long waits.
- The throughput window spans the earliest worker CREATE to the latest worker EXIT. `worker_throughput_per_time_unit` reports completions per raw hardware count. `workers_per_million_time_units` scales that rate for readability.
- `long_ready_wait` compares the longest ready wait with a configurable threshold. The default is 2,000,000 raw `time` counts. A finite observed wait alone cannot establish starvation.
- A PID identifies a process within one trace. Use the run ID, dataset, and PID together when comparing repetitions.

## Files and Outputs

| Location | Contents |
| --- | --- |
| `tools/trace_dataset.py` | Strict JSON and CSV loading, with cross-checks against source configuration and independent target identities |
| `tools/metrics.py` | State interval reconstruction, metrics, shares, and alerts |
| `tools/visualize.py` | Matplotlib PNG/SVG timelines |
| `fixtures/` | Synthetic hand-calculated traces, metadata, and independent literal expectations |
| `configs/suite.json` | Analysis configuration |
| `runs/<run-id>/inputs/` | Copies of the actual analysis inputs, including source metadata and configuration |
| `metadata.json` | Status, input and analyzer hashes, and Python and Matplotlib versions |
| `handchecks.csv` | Each hand-calculated expectation paired with the analyzer result |
| `process_metrics.csv` | Complete process metrics for each dataset and PID |
| `experiment_summary.csv` | Worker population metrics for each experiment |
| `intervals.csv` | State intervals for individual verification |
| `analysis.json` | Complete machine-readable calculations |
| `*-timeline.png/svg` | State timelines for pilot, cpu-1, sleep-1, and mixed-1 |
| `rejections.json` | Evidence of rejection for intentional overflow |

New runs use their own directories and preserve `results/`. The analyzer generates tables, JSON, and plots in a temporary directory and publishes them once all generation succeeds. Failed runs retain inputs and diagnostics and set the status to `failed`. Check for `status=passed` in the corresponding `metadata.json` before reading any output.

## Scope and Next Steps

Phase 3 validates the metrics for baseline RR. Three repetitions per workload support this validation. Formal repeated statistics and cross-policy comparisons require later phases. Phase 4 designs the priority rules and implements the new scheduler. Phase 5 calls for a matched-workload comparison with additional repetitions. The Phase 0 single-CPU tracing crash limitation still applies.

Return to the [phase overview](../README.md).
