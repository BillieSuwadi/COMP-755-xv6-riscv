# Phase 5 Repeated Comparisons and Visualization

Phase 5 passed acceptance on a single CPU (`CPUS=1`), with 60 formal measurements, `n=6` per group, and 56 passing regression tests. This phase added host-side experiment tools and used the Phase 4 native implementation unchanged. [Formal report](report.md)

Compare the retained round-robin (RR) branch with the static priority branch using the same workloads and priority vectors on one CPU. The default is six runs per group, giving 60 runs across five scenarios and two policies, and 30 matched pairs. Report individual values, sample standard deviations, ranges, paired differences, and costs to low-priority workers.

```sh
python3 phase/phase5/scripts/run.py --preflight-tests
```

Run the full regression suite first. Then build each policy, check its APIs, and run a rehearsal explicitly excluded from the results. Collect measurements serially in the previously saved order generated from a fixed seed. Keep other QEMU instances and integration tests out of the measurement window. Each run starts a fresh guest and restores the same initial `fs.img`. Failed runs are retained without automatic retries. Outputs go into a new `runs/` directory, preserving `results/`.

The workspace lock covers preflight. Only explicitly allowed smoke-test subprocesses may share the reservation by inheriting the locked file descriptor. All planned `not_started` entries are retained even if tools are missing or tests fail. Post-processing errors in metrics, WAKE pairing, or pressure evidence are written back to the affected trial and ledger. A plotting error fails the entire batch.

The source bundle contains native sources, tools, scripts, tests, configuration, and historical inputs read by Phase 2 and Phase 3 tests. To reproduce, unpack it into a separate Git checkout of the same upstream xv6 version and run the command above. The bundle excludes `.git`, and the host still needs the toolchain and Matplotlib installed. The hashes in `source-bundle.json` identify the tested version. `HEAD` is recorded for context.

Use `--config PATH` to specify a configuration. Formal configurations must retain the five Phase 4 workloads and use at least five repetitions. The `--smoke` flag allows smaller diagnostic configurations, sets `metadata.formal=false`, and produces diagnostic runs only. Use `--output-root PATH` to change the output location.

- [Experiment protocol](design.md) · [Implementation plan](implementation-plan.md) · [Default configuration](configs/suite.json)
- The runner freezes and builds the sources, collects measurements serially, validates runs, and post-processes the results. [Runner](scripts/run.py)
- The statistics module handles run ordering, descriptive statistics, matched differences, and WAKE pairing. [Statistics](../../tools/experiment_stats.py)
- [Host monitoring and locking](../../tools/host_observer.py) · [Distribution plots](../../tools/experiment_plots.py)
- Tests cover statistics against known values, pairing, failure retention, locking, monitoring, and a real QEMU smoke run. [Tests](../../tests/test_phase5.py)
- [Formal statistics](results/statistics.csv) · [Per-run values](results/comparison.csv) · [Statistics by priority](results/priority_statistics.csv) · [Manual spot checks](results/manual-check.md) · [Recalculation evidence](results/audit.json)

Each trial saves console and program output, trace CSV and metadata, independent worker identity and priority evidence, rule checks, metrics, WAKE pairs, host samples, trial UTC timestamps, and image hashes. `attempts.csv` records `valid`, `failed`, or `not_started` for every planned run. Any invalid run fails the batch and prevents publication of complete statistics.

Start with `report.md`, then read `statistics.csv`, `comparison.csv`, `priority_statistics.csv`, `paired_statistics.csv`, and the individual trials. In the statistics, `n` counts independent QEMU runs, sample standard deviations use `ddof=1`, and blank cells denote missing values. Each plotted point represents one run. The timelines use the first round, selected in advance. Time uses raw CSR counts, scaled by one million in the plots. A clock conversion is required to express those counts in seconds. Response measures CREATE to the first RUN. WAKE delay includes gates, pauses, and other kernel wakeups, so it covers several kinds of waits beyond I/O.

[Back to the phase overview](../README.md)
