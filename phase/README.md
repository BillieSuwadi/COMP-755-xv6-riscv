# Experiment phases

The [original project plan](../project_plan.md) records the initial roadmap.
This index and the individual phase reports document the implementation status.
Each phase groups its tasks, run scripts, configuration, and experimental
evidence.

| Phase | Topic | Status |
| --- | --- | --- |
| [Phase 0](phase0/README.md) | Environment, upstream baseline, and known issues | Core validation passed. The single-CPU log recovery test remains unresolved. |
| [Phase 1](phase1/README.md) | CPU-bound, sleep-heavy, and mixed workloads | Workloads and scripts are available. See the phase report for the recorded validation. |
| [Phase 2](phase2/README.md) | Scheduling traces and export | Single-CPU acceptance checks passed. The report links to complete traces and regression results. |
| [Phase 3](phase3/README.md) | Python metrics | Single-CPU RR metrics, hand calculations, real traces, and timelines passed acceptance checks. |
| [Phase 4](phase4/README.md) | Static priority scheduling | Single-CPU checks passed for static priority, retained RR behavior, scheduling rules, and the initial comparison. |
| [Phase 5](phase5/README.md) | Repeated comparisons and visualization | Single-CPU acceptance passed with 60 formal measurements, six per group. See the report for distributions, paired differences, and effects by priority. |
| [Phase 6](phase6/README.md) | Optional AI interpretation | The local DeepSeek evaluation is complete. The pressure-only answer matched all six required citations. The comprehensive answers require manual review. |
| [Phase 7](phase7/README.md) | Priority aging | The single-CPU comparison of three policies is complete with 90 valid measurements. |

## Where to find the files

- `kernel/` holds the shared kernel source. Phase 2 added tracing and Phase 4
  added optional static priority. The default policy is RR.
- `user/schedbench.c` is the xv6 benchmark used by all three Phase 1 workload
  modes.
- `tools/xv6_runner.py` handles host-side source snapshots, process cleanup,
  logging, and QEMU control.
- `tools/trace_dataset.py`, `tools/metrics.py`, and `tools/visualize.py` handle
  strict trace loading, scheduling metrics, and timelines. Shared CSV and state
  validation lives in `tools/trace_format.py`.
- `tools/experiment_stats.py`, `tools/host_observer.py`, and
  `tools/experiment_plots.py` implement Phase 5's paired run order, run-level
  statistics, host observation and locking, and repeat distributions.
- `tests/` contains host-side tool tests and real QEMU integration tests.
- Each `phase/phaseN/README.md` lists the tasks, commands, source files, and
  acceptance criteria.
- Each phase's `scripts/` and `configs/` hold its Ubuntu entry points and
  experiment parameters. Run the scripts with `python3`. The phase guides list
  extra dependencies where needed.
- `runs/<UTC-timestamp>-<random-suffix>/` holds each run's raw logs,
  configuration, metadata, and CSV files.
- `results/` holds selected small results and plots suitable for Git.
  `report.md` records conclusions, evidence, and any open issues.

Phase directories are added as needed. The original plan called for a README
as a placeholder until a future phase had scripts and results to publish.

## Reproduction and data rules

1. The Phase 0–2 QEMU runners build temporary source copies and remove them
   when finished. Phase 3 analyzes saved inputs without starting QEMU. Current
   workspace build products and disk images are preserved.
2. Phase 0 uses the upstream baseline tag. Phase 1 uses the current workspace's
   Makefile, kernel, user programs, file-system builder, and upstream test
   script.
3. Run records include Git HEAD, workspace status, actual source SHA-256
   hashes, tool versions, parameters, and host command exit codes. Use the
   source hashes to identify the actual inputs when the workspace has
   uncommitted changes.
4. Each run uses its own directory. Failures and timeouts leave metadata and
   logs. Each repetition starts a fresh QEMU instance.
5. Git ignores newly generated runs by default. Selected results and reports
   are versioned. The initial baseline logs are preserved as an exception.
6. Missing fields in historical logs are marked as unknown. Timestamps and
   rerun results are recorded only when available.
7. `passed` refers to the suite selected for that run. The Phase 0 smoke and
   full crash suites have separate results.
8. Historical reports and hashes refer to the source used at the time.
   Subsequent phases preserve those records. Phase 4 also has a tested-source
   archive of its complete source and tools.

Run the host test suite from the repository root.

```sh
python3 -m unittest discover -s tests -v
```

The suite includes QEMU integration tests and requires an installed RISC-V
toolchain and QEMU. The tests run locally without network access, sudo, Conda,
or an API key.
