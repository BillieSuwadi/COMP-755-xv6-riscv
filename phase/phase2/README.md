# Phase 2: Scheduling Traces and Export

Capture reliable scheduling traces for the Phase 1 workloads while retaining upstream round-robin (RR) process selection. [Design](design.md) · [Verification report](report.md)

The historical report records schema 1 results. Phase 4 added compatible schema 2 and records actual priorities. Reruns with the current script still select RR explicitly and now emit schema 2. The original data remains in schema 1. [Phase 4 design](../phase4/design.md)

## Tasks and Acceptance Criteria

- [x] Define events, states, time units, sequence numbers, experiment scope, and overflow behavior.
- [x] Bound the kernel buffer to 8192 events. On overflow, count and discard new events, preserving the recorded prefix.
- [x] Provide owner-controlled reset, start, stop, and information operations, plus safe batched reads.
- [x] Trace successful fork, initial readiness, running, timer preemption, actual sleep, normal and kill-triggered wakeups, and exit.
- [x] Release all trace locks before `sched` or `copyout`. Keep logging and dynamic allocation out of the hot path.
- [x] Export CSV from user space after stopping. Archive the version, parameters, source checksums, and full logs.
- [x] Test ownership, bad pointers, partial `copyout` failure, out-of-bounds batches, repeated control operations, reset, owner death, and overflow.
- [x] Manually verify a small example and check traces for all three workloads. Match every workload PID to a complete trace from creation to exit.
- [x] Complete the final repeated experiments, the full upstream user tests with tracing disabled and continuously enabled, and the acceptance report.

A normal run requires `dropped=0`, consecutive sequence numbers, nondecreasing timestamps, and a state chain that reaches EXIT for every target. At most one observed process may be RUNNING on the same CPU at a time. The controller uses ATTACH to mark the boundary for an existing process. Deliberate overflow must be reported as incomplete, and the normal data validator must reject it.

## How to Run

Run these commands from the repository root with the Python standard library.

```sh
# Run API tests, a small example, deliberate overflow, and three repetitions of each workload with CPUS=1
python3 phase/phase2/scripts/run.py

# Also run the full upstream usertests suite with tracing disabled and with tracing enabled
python3 phase/phase2/scripts/run.py --upstream-tests

# Run all added host tests, including QEMU integration tests
python3 -m unittest discover -s tests -v
```

The runner uses the default suite configuration. Use `--config PATH` to choose a different configuration and `--output-root PATH` to change the run directory. The runner copies the kernel, user programs, and test driver into a temporary build directory to preserve the workspace disk image. Each workload run starts a fresh QEMU instance. Normal experiments typically use a capacity of 8192, and the deliberate overflow test uses a capacity of 4. [Default suite](configs/suite.json)

These commands also work directly in the xv6 shell.

```text
tracetest
tracebench 8192 tracecase
tracebench 8192 schedbench cpu 3 100 2000000 0
tracebench 8192 schedbench sleep 3 10 200000 2
tracebench 8192 schedbench mixed 4 20 10000000 2
```

`tracebench` clears and starts the trace, uses fork and exec to launch the target, waits, stops tracing, and prints the metadata and CSV. It returns a nonzero status if the target fails or the buffer overflows. The CSV is still available for troubleshooting, and complete measurements require an overflow-free trace. The full upstream user tests typically overflow the buffer when tracing is enabled. That run checks stability and reports the upstream test outcome and trace completeness independently.

## Reading the Artifacts

Each `runs/<run-id>/` directory contains the following files.

- `metadata.json` and `config.json` record the configuration, version, source and runner SHA-256 checksums, and pass or fail status.
- `build.log` and `console.log` preserve the build output and the full console, including failed runs.
- `api-tests.log` records the kernel API test results.
- `pilot.csv`, `pilot-meta.json`, and `pilot-validation.json` describe the small example for manual verification.
- `cpu-N.csv`, `sleep-N.csv`, and `mixed-N.csv` record the individual workload traces, with corresponding metadata, validation results, and command logs.
- `overflow.csv` and its accompanying JSON files contain the deliberately incomplete prefix. Metric calculations require a complete trace.
- `usertests.log` and `usertests-enabled.log` are generated when regression testing is enabled. If upstream tests fail, the runner saves the additional `test-xv6.out` output in a detail log.

`results/` holds selected evidence, summary CSVs, a manual verification table, and a source snapshot from Phase 1 before tracing was implemented. Git ignores new runs by default, and the runner preserves the selected results.

## Source Files and Read Interface

| File | Responsibility |
| --- | --- |
| `kernel/trace.h` | Shared ABI, constants, event and metadata structures |
| `kernel/trace.c` | Buffer, session, ownership, and three system calls |
| `kernel/proc.c` | State-transition trace hooks, preserving RR selection order |
| `kernel/trap.c` | Atomic tick increments under the existing lock to avoid acquiring `tickslock` in reverse order during tracing |
| `user/tracebench.c` | Wrap the target command and export after stopping |
| `user/tracecase.c` | Small fork → pause → exit/wait example |
| `user/tracetest.c` | Interface and boundary tests |
| `tools/trace_format.py` | Validate format, state chains, completeness, and known target PIDs. Metric calculation is outside its scope. |

The interfaces are `trace_ctl(operation, capacity)`, `trace_info(info*)`, and `trace_read(events*, offset, count)`. Control operations are CLEAR, START, and STOP. CLEAR must precede START. While active, the session allows information queries but prevents clearing and event reads. Each read returns up to 8 entries without consuming any events, so a failed read can be retried. Exiting automatically stops the trace and releases the owner's claim.

## Interpreting Events

The CSV columns are `sequence,time,ticks,cpu,pid,ppid,event,old_state,new_state,policy,priority,reason`.

- `sequence` gives the global order within a session. Several distinct events can occur in the same tick.
- `time` is a raw hardware counter value. `ticks` counts uptime ticks and uses a different unit.
- SLEEP can come from a program calling `pause` or from a kernel wait during operations such as exec or pipe access. Identifying a device requires additional evidence.
- In xv6, `pause(n)` can wake on each timer tick, check its condition, and sleep again, so one call can produce several SLEEP/WAKE pairs.
- The CPU on a WAKE event is the CPU that performed the wakeup. RUN identifies when the target actually begins executing.
- CREATE marks logical creation just before a successful fork is published, after memory copying. EXIT marks the transition to ZOMBIE, after file cleanup has started.
- ATTACH marks the point when the controller joins the trace. Full-lifetime metrics require the complete trajectories recorded for target commands and workers.

The trace covers the controller and descendants forked after START. Existing children and unrelated background processes are outside its scope. The system may be active during intervals with no observed target running. Event timestamps come from the trace hooks and include recording overhead. Exact hardware context-switch boundaries require a different measurement.

This phase accepts trace correctness and runtime stability. Phase 3 covers metric calculation, and Phases 4–5 cover anomaly analysis and algorithm comparisons. The Phase 0 single-CPU crash log limitation remains open. Formal verification covers `CPUS=1`. SMP validation remains pending.

[Phase overview](../README.md)
