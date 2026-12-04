# Phase 7 Priority Aging

The experiment completed 90 valid measurements and the full upstream xv6 user tests for all three policies. The report presents the results, charts, and trade-offs. [Experiment report](report.md)

This phase compares round-robin (RR), static priority, and priority with aging on a single CPU (`CPUS=1`). Aging improves effective priority by four levels for each consecutive ready tick, up to priority 0. The timer restarts each time a process becomes ready. The scheduling API continues to report the base priority. [Design](design.md) · [Implementation checklist](implementation-plan.md)

Run the following command from the repository root. After the host tests, upstream xv6 user tests for all three policies, and API checks finish, the script starts 90 QEMU instances in sequence from an isolated source copy. Each batch writes to its own subdirectory under `runs/`.

```sh
python3 phase/phase7/scripts/run.py
```

Use the following command to start aging manually. The Makefile defaults to RR when the policy is omitted.

```sh
make CPUS=1 SCHED_POLICY=AGING qemu
```

The full regression suite requires a Git checkout of this project and the historical archives. To restore the capture source bundle in a fresh checkout, also copy Phase 4's `results/tested-source.tar.gz` and `results/source-bundle.json`, plus Phase 5's `results/`. The frozen Phase 5 regression tests use the Phase 4 files, and the Phase 6 input checks use the Phase 5 results. Once the archives and configuration are in place, rerun the same command.

You can recalculate the formal batch directly from the repository's `results/` without starting QEMU. Choose an output directory that does not exist yet. The audit verifies traces, statistics, build provenance, and upstream test logs.

```sh
python3 phase/phase7/reanalyze.py "$PWD" phase/phase7/results phase/phase7/runs/offline-replay
python3 phase/phase7/audit.py "$PWD" phase/phase7/runs/offline-replay
```

[Back to the phase overview](../README.md)
