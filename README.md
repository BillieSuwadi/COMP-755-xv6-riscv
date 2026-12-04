# xv6 Scheduler Experiments

This COMP-755 Operating Systems project uses xv6 on RISC-V to study how CPU
scheduling affects process latency and fairness. It adds controlled workloads,
kernel event tracing, and a Python analysis pipeline. The experiments compare
xv6's default round-robin scheduler (RR), static priority scheduling, and
priority scheduling with aging under the same single-CPU workloads.

## Main findings

- In 60 runs across five workloads, static priority reduced mean ready wait in
  the CPU-bound, mixed, and pressure scenarios. In the pressure scenario, each
  run's longest continuous worker ready wait averaged 1.003 million raw RISC-V
  time CSR counts with RR and 12.403 million with static priority.
  [Phase 5 report](phase/phase5/report.md)
- In the 90-run follow-up, aging shortened the lowest-priority worker's mean
  longest continuous ready wait by 39.6% relative to static priority in the
  pressure scenario. The highest-priority worker's mean turnaround rose by
  9.0%, and the throughput difference varied in sign across repetitions.
  [Phase 7 report](phase/phase7/report.md)

These results describe five fixed workloads on one Ubuntu/QEMU host with
`CPUS=1`. The baseline build, boot, and upstream user tests passed. The
single-CPU file-system log recovery test did not trigger recovery in 20 attempts,
and its cause remains open. [Phase 0 report](phase/phase0/report.md)

## Quick start

Install GNU Make, a host C compiler, a RISC-V GCC/binutils cross-toolchain, and
`qemu-system-riscv64` 7.2 or newer. In the repository root, boot xv6 with RR and
run the smoke test at the xv6 prompt.

```sh
make CPUS=1 qemu
```

```text
$ forktest
```

Press `Ctrl-A`, then `x` to exit QEMU. Use the same CPU count to boot either
priority policy.

```sh
make CPUS=1 SCHED_POLICY=PRIORITY qemu
make CPUS=1 SCHED_POLICY=AGING qemu
```

## Project phases

| Phase | Goal and deliverable |
| --- | --- |
| [0. Baseline](phase/phase0/README.md) | Pin the upstream xv6 source and archive build, boot, and regression evidence. |
| [1. Workloads](phase/phase1/README.md) | Run repeatable CPU-bound, sleep-heavy, and mixed workloads with `schedbench`. |
| [2. Tracing](phase/phase2/README.md) | Export kernel scheduling events and validate their order, state transitions, and event loss. |
| [3. Metrics](phase/phase3/README.md) | Derive process metrics and timelines from traces, then check the results against hand calculations. |
| [4. Static priority](phase/phase4/README.md) | Define and test priority selection, equal-priority rotation, priority inheritance, and compatibility with RR. |
| [5. Repeated comparison](phase/phase5/README.md) | Compare RR and static priority in 60 runs and report distributions, paired differences, and low-priority wait. |
| [6. AI interpretation](phase/phase6/README.md) | Generate offline evidence summaries and evaluate local DeepSeek answers against archived measurements. |
| [7. Priority aging](phase/phase7/README.md) | Compare all three policies in 90 runs and measure the effect of aging on long ready waits and turnaround. |

## Repository structure

| Path | Contents |
| --- | --- |
| [`kernel/`](kernel/) | The xv6 kernel, including the scheduler in [`proc.c`](kernel/proc.c) and event tracing in [`trace.c`](kernel/trace.c). |
| [`user/`](user/) | xv6 programs, including [`schedbench.c`](user/schedbench.c), [`schedtest.c`](user/schedtest.c), and [`tracebench.c`](user/tracebench.c). |
| [`mkfs/`](mkfs/) | Host utility that builds the xv6 file-system image. |
| [`tools/`](tools/) | Shared Python code for QEMU control, trace validation, metrics, statistics, and plots. |
| [`tests/`](tests/) | Host-side tests and QEMU integration tests. |
| [`phase/`](phase/README.md) | Phase guides, run scripts, configurations, reports, and archived results. |

Each phase guide links to the relevant source, commands, and evidence. Where
available, `scripts/` holds the phase entry point, `configs/` holds its inputs,
and `results/` holds selected logs, data, and plots. Experiment runners write
new runs to separate directories and record the configuration, source hashes,
and outcome, including failures.

## Reproduce the comparisons

Use the [Phase 5 guide](phase/phase5/README.md) for RR versus static priority and
the [Phase 7 guide](phase/phase7/README.md) for the three-policy comparison.
The guides specify the historical archive inputs and host requirements. Full
captures use Python 3, Matplotlib, and the Ubuntu/QEMU environment described in
the reports.

```sh
python3 phase/phase5/scripts/run.py --preflight-tests
python3 phase/phase7/scripts/run.py
```

The published results can also be explored without booting xv6. Start with the
[Phase 5 paired statistics](phase/phase5/results/paired_statistics.csv) or the
[Phase 7 longest-wait distribution](phase/phase7/results/max-ready-wait-distribution.png).
The Phase 7 guide includes commands to recompute and audit the archived results
offline.

The [original project plan](project_plan.md) and [directory proposal](Project_structure.md)
record the early design. See the [upstream xv6 README](README) for credits and
the [license](LICENSE) for redistribution terms.
