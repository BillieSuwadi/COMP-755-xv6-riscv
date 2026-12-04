# Phase 5 Repeated Comparison and Evaluation Report

[Run instructions](README.md) · [Experiment protocol](design.md) · [Per-run results](results/comparison.csv) · [Statistics](results/statistics.csv) · [Recalculation evidence](results/audit.json)

## Acceptance Results

**Phase 5 met its acceptance goals on a single CPU (`CPUS=1`).** It retained the Phase 4 kernel, workloads, and scheduling algorithms and completed 60 valid measurements in 30 matched pairs across five scenarios and two policies. Each scenario ran round-robin (RR) first three times and static priority first three times. The traces contain 10,027 events with `dropped=0`. The 240 complete traced targets include 180 worker observations. The independent sample size is six runs per group (`n=6`).

Mean wait decreased in some scenarios while low-priority tail waits increased. The performance of static priority depended on the workload.

## Conditions and Version

The final formal batch, `20261118T225119Z-3758ce93`, ran on 2026-11-18 from 22:52:24 to 22:56:09 UTC (17:52 to 17:56 US Eastern time).

```sh
python3 phase/phase5/scripts/run.py --preflight-tests
```

- Both policies were built in advance from the same frozen Phase 4 native sources. Each source SHA-256 matched the final Phase 4 results, and the running policy and API were checked after boot.
- The same five scenarios, parameters, and priority vectors were used, with fixed seed 20261118. The scenario order was shuffled each round. The two policies for each scenario and round ran consecutively, and the starting policy alternated. The order was saved in advance. [Run order](results/order.json)
- Each policy ran one rehearsal excluded from the statistics. Every formal run started a fresh QEMU instance and restored the same pristine `fs.img`. The initial disk hashes matched across both policies and all runs, so the measurement guests started cold.
- The runner held an exclusive workspace lock for testing, builds, API checks, rehearsals, and serial collection. Runs were spaced 0.25 seconds apart. During collection, the team ran no other tests or builds, and the raw console logs showed no compiler calls.
- The metadata records UTC timestamps, tool versions, and kernel, disk, and source hashes. The source consistency check passed after collection. The source bundle and manifest identify the uncommitted version used for the experiment. [Metadata](results/metadata.json) · [Source bundle](results/tested-source.tar.gz) · [Source manifest](results/source-bundle.json)
- The attempt ledger retains all 60 planned entries, with 60 `valid`, 0 `failed`, and 0 `not_started`. The runner made no automatic retries or performance-based exclusions. [Attempt ledger](results/attempts.csv)

Across 2,160 samples, host monitoring observed no other visible `qemu-system-riscv64` instances and recorded zero monitoring errors. The 1-minute load average ranged from 1.3091 to 3.8115, with a mean of 1.7807. The busy fraction sampled from `/proc/stat` ranged from 0 to 0.5258. These values describe the sampled environment and were recorded without filtering slow runs. Detection covers visible RV64 QEMU instances. Processes outside the visible PID namespace, RISC-V 32-bit QEMU instances, and other host workloads limit what can be inferred about physical host activity.

## How to Read the Statistics

The analysis first aggregates workers within each run, then calculates the mean, median, sample standard deviation (`ddof=1`), minimum, and maximum across six runs for every scenario and policy. All fields are in `statistics.csv`. In the tables below, ± gives the sample standard deviation to describe variation across runs. Time is in **millions of raw RISC-V time CSR counts**. Per-run and per-process tables also retain tick counts.

### Mean Wait Across Repeated Runs

| Scenario | RR mean ± SD | RR six-run range | Static priority mean ± SD | Static priority six-run range |
| --- | --- | --- | --- | --- |
| equal | 10.158660 ± 0.091244 | 10.095637–10.336295 | 10.310700 ± 0.306104 | 10.146090–10.934080 |
| cpu | 10.172031 ± 0.062577 | 10.096369–10.250165 | 5.160962 ± 0.052149 | 5.100765–5.226709 |
| sleep | 0.120650 ± 0.007018 | 0.112110–0.131719 | 0.139434 ± 0.013173 | 0.116824–0.152880 |
| mixed | 8.836798 ± 0.217592 | 8.648269–9.204014 | 6.042003 ± 0.063405 | 5.945828–6.113528 |
| pressure | 12.243805 ± 0.142979 | 12.119736–12.521636 | 6.213968 ± 0.045522 | 6.143292–6.261996 |

### Turnaround and Longest Ready Wait

The turnaround columns average each run's mean worker turnaround across six runs. The longest ready wait columns average the longest continuous worker ready interval from each run. Parentheses give the highest such interval across the six runs. Cumulative wait sums separate ready intervals.

| Scenario | RR mean turnaround | Static priority mean turnaround | RR longest ready wait, mean (peak) | Static priority longest ready wait, mean (peak) |
| --- | --- | --- | --- | --- |
| equal | 15.304847 | 15.536169 | 2.009485 (2.031842) | 2.005412 (2.007016) |
| cpu | 15.346436 | 10.351669 | 2.005080 (2.005485) | 10.314487 (10.490366) |
| sleep | 19.543335 | 19.489117 | 0.022331 (0.028339) | 0.021607 (0.023112) |
| mixed | 27.447526 | 27.524348 | 1.443579 (1.473811) | 11.924587 (12.136945) |
| pressure | 24.615659 | 18.585666 | 1.002966 (1.003322) | 12.403178 (12.497792) |

Mean waits and turnaround fell in the CPU and pressure scenarios. In the mixed scenario, mean wait fell and mean turnaround was slightly higher. The equal-priority scenario varied across runs, and waits in the sleep scenario were small under both policies. These six-run comparisons are descriptive, with statistical significance and general performance outside the scope of the analysis. The tables and plots retain every run, including the slower equal-priority run.

### Paired Differences and Costs by Priority

Subtract RR from static priority (`PRIORITY−RR`) for matching scenarios and rounds. A negative value indicates a decrease in the metric. The paired statistics describe the distribution of six differences per scenario. [Paired differences](results/paired_differences.csv) · [Paired statistics](results/paired_statistics.csv)

| Scenario | Mean wait difference, mean ± SD | Mean difference in longest ready wait |
| --- | --- | --- |
| equal | +0.152040 ± 0.346986 | −0.004074 |
| cpu | −5.011069 ± 0.064272 | +8.309407 |
| sleep | +0.018785 ± 0.013755 | −0.000725 |
| mixed | −2.794795 ± 0.187826 | +10.481008 |
| pressure | −6.029837 ± 0.182147 | +11.400212 |

The priority statistics group workers by priority and role within each run before aggregating across the six independent runs. Selected groups are shown below. [Statistics by priority](results/priority_statistics.csv)

| Scenario / worker | RR mean cumulative wait | Static priority mean cumulative wait | RR mean longest ready wait | Static priority mean longest ready wait |
| --- | --- | --- | --- | --- |
| cpu / priority 4 | 10.031624 | 0.011250 | 2.005080 | 0.007332 |
| cpu / priority 28 | 10.304050 | 10.326641 | 2.004408 | 10.314487 |
| pressure / priority 0 | 12.116158 | 0.011997 | 1.002937 | 0.004472 |
| pressure / priority 31 | 12.371452 | 12.415939 | 1.002596 | 12.403178 |
| mixed / priority 24 sleep | 11.311412 | 16.098260 | 1.443579 | 11.924587 |

For a low-priority worker, similar cumulative waits can contain very different longest continuous waits. The low-priority sleep worker in the mixed scenario also waited longer in total. The pressure workload completed after showing finite postponement. Starvation risk under sustained high-priority work remains an open question.

## Response, Wakeups, and Other Metrics

As in Phase 3, response is the first RUN minus CREATE. It measures startup and often precedes the worker's priority setting. Runtime comes from recorded RUNNING intervals and includes kernel and tracing overhead. The context-switch edge count adds dispatch and deschedule edges, including when the same process is selected again.

This phase paired 1,792 worker WAKE-to-next-RUN intervals. The analysis averages the observed intervals within each run before calculating statistics across six independent runs. Runs with no WAKE observations would record `null`. Every group in this batch had observations.

| Scenario | RR mean of six per-run WAKE delays | Static priority mean of six per-run WAKE delays |
| --- | --- | --- |
| equal | 0.599083 | 0.640071 |
| cpu | 0.639384 | 5.149431 |
| sleep | 0.005375 | 0.006233 |
| mixed | 0.257825 | 0.268557 |
| pressure | 0.235841 | 6.202393 |

WAKE events include startup gates, pauses, and other kernel waits. The longer CPU and pressure delays primarily reflect ready time after gate release. The delays cover several mechanisms, so direct I/O or interactive responsiveness benchmarks would require separate measurements. The wake-delay table records PID, sequence, reason, and both time units for every pair. [WAKE delays](results/wake_delays.csv)

The comparison and process-metrics tables contain shares, Jain's index, throughput, and context-switch edge counts. All fixed work eventually completed. For the CPU and pressure scenarios, Jain's index over the full lifecycle was close to 1, reflecting cumulative allocation across the entire run. Assessing fairness during the run requires timing individual allocations. Throughput uses the worker observation window and raw counts. A clock conversion is required to express throughput per second.

## Charts and Trace Evidence

- Each point represents one independent run. The box plots show the median and distribution, with all six measurements visible. [Mean wait distribution](results/waiting-distribution.png)
- [Turnaround distribution](results/turnaround-distribution.png) · [Longest ready wait distribution](results/max-ready-wait-distribution.png) · [WAKE delay distribution](results/wake-delay-distribution.png)
- The timelines use the first round, selected in advance. Green marks RUNNING, orange RUNNABLE, gray SLEEPING, and blue USED. The controller is excluded, and the command process appears separately.

| Scenario | RR | Static priority |
| --- | --- | --- |
| equal | [Timeline](results/equal-RR-timeline.png) | [Timeline](results/equal-PRIORITY-timeline.png) |
| cpu | [Timeline](results/cpu-RR-timeline.png) | [Timeline](results/cpu-PRIORITY-timeline.png) |
| sleep | [Timeline](results/sleep-RR-timeline.png) | [Timeline](results/sleep-PRIORITY-timeline.png) |
| mixed | [Timeline](results/mixed-RR-timeline.png) | [Timeline](results/mixed-PRIORITY-timeline.png) |
| pressure | [Timeline](results/pressure-RR-timeline.png) | [Timeline](results/pressure-PRIORITY-timeline.png) |

The same directory contains SVG versions of all charts. Trace CSVs are in the trials directory. The manual checks give sequences and PIDs, including the selection of the same high-priority process after timer preemption. [Trial files](results/trials/) · [Manual checks](results/manual-check.md)

## Testing, Review, and Recalculation

- Before final capture, all 56 tests passed, including real QEMU integration and 17 new Phase 5 tests. [Preflight test log](results/preflight-tests.log)
- Both policies passed `schedtest` and `tracetest`, and each completed a rehearsal excluded from the statistics. All 60 valid traces passed checks for sequences and states, single-CPU exclusivity, complete targets and priorities, configuration, roles, checksums from computation, and partition identities.
- Across both policies, there were 3,481 candidate-set checks, including 1,778 strict priority selection checks and 1,703 RR checks in which priorities could be ignored. Another 181 controlled checks covered round-robin selection among ties. No rule violations were found.
- An independent read-only review found 5 Important issues. Six regression tests reproduced the issues before fixes to preflight locking, the failure ledger and post-processing status, startup host identity, and source bundle dependencies for tests. The fixes preserved native sources and metric definitions. The remaining minor finding concerned detection limited to RV64 QEMU, which is documented above.
- After the fixes, the full suite and formal capture ran again. The final report uses the six runs per group from the final batch. The first batch's metadata, 60-entry ledger, summaries, and source bundle were preserved, and its full raw output remains in `runs/20261118T224333Z-5c590984`. The final batch was selected because the tools had been fixed, independent of measured performance. [Pre-review archive](results/history/pre-review/)
- After capture, the author recalculated and checked all 60 raw outputs against CSVs, metadata, identities, priorities, rules, and metrics. Independent calculations matched the reported means, medians, sample standard deviations, ranges, and paired differences. The source bundle hashes and the time and tick partition identities for all 240 targets passed. This audit covered the formal results and report that were incomplete during review and retained the checkable evidence. [Recalculation audit](results/audit.json) · [Audit script](results/post-capture-audit.py)

The complete set of 75 upstream xv6 user tests for RR and static priority passed in Phase 4 and provides native regression evidence because Phase 5 used identical native sources. Phase 5's final batch added a fresh run of 56 regression tests, API checks for both policies, and 60 valid workload measurements.

## Limitations

Acceptance covers `CPUS=1`, five fixed workloads, one Ubuntu/QEMU environment, and six runs per group. Scaling to multiple CPUs or other interactive workloads requires separate tests. The scheduling implementation in this phase uses static priorities without aging or starvation prevention. Raw time units, tracing overhead, and host process visibility also limit interpretation. The upstream RWX linker warning and the Phase 0 single-CPU logging crash trigger limitation remain open.

At the close of Phase 5, the source, the user's existing edits, and their staging area were preserved. The work at that point had not been committed or pushed, and optional Phase 6 and Phase 7 work had not yet started.
