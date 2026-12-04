# Phase 3: Metrics and Validation Design

The phase handoff calls for Python parsing and validation, scheduling metrics, hand-calculated tests, and the first baseline round-robin (RR) table and timelines. The implementation is confined to host tools and phase materials. The kernel, trace protocol, and scheduling rules stay as they were.

## Inputs and Validation Scope

Read the Phase 2 CSV, corresponding metadata and end-of-trace JSON, independent validation PID list, and source run metadata and configuration. Rerun the Phase 2 structural and complete lifecycle validation for the current inputs, including inputs previously marked `passed`. Check the worker count against the source configuration and identify targets and parent-child relationships from the independent PID list. The checks must detect a worker omitted entirely. Save each input with its SHA-256 hash and retain the source run's source and tool inventory. Metrics require `CPUS=1`, schema 1, RR, a successful child command, and zero overflow.

Reject overflow, sequence gaps, malformed data, backward timestamps, invalid transitions, a missing EXIT or entire worker, and failed child commands. Report the reason for an incomplete trace and suppress partial metrics. A complete process requires a CREATE event. The controller is a boundary process and is excluded. Output all complete CREATE → EXIT targets, including the command process and workers, and use workers as a separate comparison population.

## Metric Definitions

Each event records `time` (raw RISC-V time CSR counts) and `ticks` (uptime ticks). Calculate metrics separately with `_time` and `_ticks` suffixes and retain those original units. Sequence numbers order events with equal counts or ticks. Zero-duration intervals are valid.

For a complete process, its arrival is the CREATE event for a successful fork and its completion is EXIT.

- `turnaround` = EXIT − CREATE.
- `response` = first RUN − CREATE, including setup between logical creation and READY.
- `setup` = sum of USED intervals.
- `waiting` = sum of RUNNABLE intervals, from READY, WAKE, or PREEMPT to the next RUN.
- Observed `runtime` = sum of RUNNING intervals, from RUN to PREEMPT, SLEEP, or EXIT. It includes user time, kernel time, and observation error from the hooks.
- `sleeping` = sum of SLEEPING intervals, from SLEEP to WAKE.
- Verify `turnaround = setup + waiting + runtime + sleeping` in both time units.
- `ready_interval_count` and `max_ready_wait` report the number of ready wait intervals and the longest wait. They include zero-duration intervals.
- `dispatch_count` is the RUN count. `deschedule_count` is the sum of PREEMPT, SLEEP, and EXIT counts.
- `scheduler_context_switch_edges` sums dispatches and deschedules. It counts `swtch` edges between a process and the scheduler, including a return to the same PID. Report `preempt_count` separately.

The boundaries come from trace hooks and approximate hardware switch points. CREATE follows the copying performed by fork, and EXIT follows resource cleanup. The resulting intervals cover only the specified trace boundaries within those system calls.

## Process Populations, Shares, and Alerts

Each experiment specifies a population of worker PIDs. Report the command process separately and exclude the controller.

- `worker_share_pct` uses a worker's runtime as the numerator and total worker runtime as the denominator. `target_share_pct` uses all complete targets as its denominator. Both describe the selected process population only.
- Jain's index = (Σ worker runtime)² / (n × Σ runtime²). Calculate it for both hardware counts and uptime ticks and return `null` for a zero denominator. The index describes cumulative runtime over complete lifecycles. Equal fixed workloads may naturally yield values near 1 when they all finish. Evidence for fairness and starvation requires examining scheduling during execution.
- The worker window spans the earliest worker CREATE to the latest worker EXIT. Throughput divides the worker count by the window duration in original count units. Also report completions per million hardware counts for readability.
- Set `long_ready_wait` when `max_ready_wait_time` is at least the configured threshold, which defaults to 2,000,000 raw counts. Report the threshold and the PIDs that trigger it in raw count units. The alert identifies long waits. A finite observed wait alone cannot establish starvation.

## Verification and Outputs

First calculate expected results by hand for immediate and delayed runs, preemption and resumption, sleep and wakeup, overlapping processes, equal-tick and zero-duration intervals, and zero runtime denominators. Then verify malformed and incomplete inputs. Analyze the 10 valid traces archived in Phase 2 and verify overflow rejection. Capture another set of repetitions for the three Phase 2 workloads to exercise the real input path.

The Python standard library handles parsing and metrics. Matplotlib's Agg backend generates standalone PNG/SVG timelines. The dependencies require neither an LLM SDK nor Conda. The experiments cover only baseline RR. Each run writes to `phase/phase3/runs/`. Curated input validation, process and experiment CSVs, plots, manual checks, and the report go in `results/`. The known Phase 0 tracing crash limitation remains in effect.
