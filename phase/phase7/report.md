# Phase 7 Priority Aging Experiment Report

**In the single-CPU pressure scenario, aging reduced the mean longest continuous ready wait at priority 31 by 39.6%. Mean turnaround at priority 0 increased by 9.0%, and throughput differences varied in sign.** All six pairs showed shorter low-priority waits and longer high-priority turnaround. [Per-round paired differences](results/priority_paired_differences.csv) · [Grouped statistics](results/priority_paired_statistics.csv)

## Pressure Scenario

Time metrics are in millions of raw RISC-V time CSR counts. The table reports means and sample standard deviations across six independent QEMU runs. Throughput is the number of workers completed per million counts over the worker observation window.

| Metric | RR | Static priority | Priority with aging |
| --- | ---: | ---: | ---: |
| Longest continuous ready wait at priority 31 | 1.002313 ± 0.000042 | 12.344587 ± 0.101594 | 7.451595 ± 0.021060 |
| Turnaround at priority 0 | 24.581062 ± 0.458900 | 12.357375 ± 0.101913 | 13.465892 ± 0.159922 |
| Scenario throughput, six-run mean | 0.080793 | 0.080516 | 0.080561 |

- Subtracting static priority from aging gives a difference of −4.893 ± 0.110 million counts in the longest wait at priority 31, with a six-round range of −5.049 to −4.758. The turnaround difference at priority 0 was +1.109 ± 0.175, ranging from +0.855 to +1.325.
- The mean throughput difference was about +0.000045, with paired differences from −0.001125 to +0.001477. This batch is too small to establish a consistent change in throughput.
- RR still had shorter maximum waits for low-priority workers. With aging, low-priority waits remained above the two-million-count warning threshold retained from Phase 5. Aging reduced long waits for this workload. Longer workloads or workloads with continuous arrivals are needed to study starvation risk.

## Five Scenarios

For each run, take the longest continuous ready wait across all workers, then average those values across six runs. The unit is millions of raw CSR counts. The first table shows the values for each priority group.

| Scenario | RR | Static priority | Priority with aging |
| --- | ---: | ---: | ---: |
| equal | 2.006 | 2.005 | 2.005 |
| cpu | 2.005 | 10.312 | 5.431 |
| sleep | 0.021 | 0.022 | 0.021 |
| mixed | 1.442 | 11.877 | 5.447 |
| pressure | 1.003 | 12.345 | 7.452 |

Tail waits also improved in the CPU and mixed scenarios. The three policies had similar tail waits in the equal-priority and sleep scenarios. The change in mean turnaround depended on the workload. From static priority to aging, it rose from 10.331 to 11.739 in the CPU scenario and fell from 27.497 to 26.656 in the mixed scenario. The statistics include individual values, means, medians, standard deviations, and ranges for every scenario. [Per-run results](results/comparison.csv) · [Statistics](results/statistics.csv) · [Longest ready wait distribution](results/max-ready-wait-distribution.png) · [Turnaround distribution](results/turnaround-distribution.png)

## What the Traces Show

Aging improves effective priority by four levels per consecutive ready tick, up to priority 0. Once a process gets CPU time, the timer starts over the next time it becomes ready. Ties use the round-robin cursor, and the trace records the configured base priority.

In the first pressure run with aging, PID 6, with base priority 31, woke at event 37 and waited until dispatch at event 55. Eight ticks elapsed, and the raw trace time difference was 7,449,946 counts. At event 54, the timer had just preempted PID 5 at priority 0. PID 6 had reached effective priority 0 and could participate in the round-robin choice among tied processes. Aging changed at least one dispatch in each of the six pressure runs. Recalculating 1,760 aging dispatch choices and six controlled checks of round-robin tie-breaking over the recorded intervals found no violations of the specified rules. [Raw pressure trace](results/trials/013-pressure-1-AGING/trace.csv) · [Aging timeline](results/pressure-AGING-timeline.png) · [Static priority timeline](results/pressure-PRIORITY-timeline.png) · [RR timeline](results/pressure-RR-timeline.png)

## Verification and Reproduction

The formal batch, `20261118T235658Z-2d8114ac`, ran from 00:06:22 to 00:11:59 UTC on 2026-11-19. It reused the five Phase 5 workloads and parameters and completed six runs per policy and scenario, for 90 valid measurements. Each scenario covered all six policy orders. Each policy was built separately from the same frozen sources. The initial disk hashes matched, and QEMU restarted for every run. The 90 traces contain 15,105 events with zero drops, covering 270 worker observations and 360 complete traced targets. Across 3,227 host samples, the monitor observed no other visible RV64 QEMU instances. Sampling was limited to visible PIDs. [Attempt ledger](results/attempts.csv) · [Source bundle](results/tested-source.tar.gz) · [Capture metadata](results/metadata.json)

- RR, static priority, and aging each passed all 75 upstream xv6 user tests, along with the scheduling and trace API checks. Each policy then ran one rehearsal excluded from the statistics. [RR upstream log](results/RR/usertests.log) · [Static priority upstream log](results/PRIORITY/usertests.log) · [Aging upstream log](results/AGING/usertests.log)
- Before capture, all 63 host tests passed. Review found that the paired summaries by priority mixed different metrics and that the tie-breaking check missed some tied candidates. After fixing these issues, the analysis was recalculated from all 90 raw outputs, metrics were summarized separately, and each group was verified to have `n=6`. Results record whether the expected improvement occurred. All 90 captures contributed to the final results. The full host regression suite passed 65 tests after the fixes. [Recalculation version](results/post-capture-analysis.json) · [Recalculation audit](results/audit.json) · [Host regression log](results/post-review-tests.log)
- The analysis uses Phase 5's lifecycle definitions and raw count units. Startup response and wake-to-run delay are measured separately, and Jain's index uses cumulative shares. The six runs per fixed workload describe the observed results. Phase 7 acceptance applies to a single CPU, these workloads, and the four-levels-per-tick setting.

The phase README gives the reproduction commands and historical dependencies. The source bundle captures the version used for collection, and the hashes for the final analysis sources are recorded separately. [Reproduction commands](README.md)
