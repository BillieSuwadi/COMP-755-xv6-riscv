# Phase 2 Experiment and Acceptance Report

[Tasks and run instructions](README.md) · [Design](design.md) · [Selected summary](results/summary.csv)

Verification took place on 2026-11-16 US Eastern time. Run IDs use UTC and show the date as 2026-11-17.

## Results

Phase 2 passed acceptance with `CPUS=1`. It implemented process-subtree scheduling traces, owner controls, safe export, and integrity checks, preserving upstream round-robin (RR) selection order. Priority scheduling and the Phase 3 metrics engine were outside this phase. The verified traces are ready for parsing and metric validation in Phase 3.

The final normal experiment used run `20261117T005258Z-0f98b0cb`. The API tests passed. The small example and three repetitions of each of the three workloads passed, producing 10 complete traces. Every normal trace reported `dropped=0`. The validator correctly rejected a separate, deliberately overflowing trace as incomplete.

## Artifacts

- The kernel's trace buffer holds up to 8192 events, preserves the recorded prefix on overflow, and is disabled by default.
- Trace events include CREATE, READY, RUN, PREEMPT, SLEEP, WAKE, and EXIT, plus ATTACH to mark the controller boundary.
- The `trace_ctl`, `trace_info`, and `trace_read` system calls support batched `copyout` after STOP, keeping kernel memory inaccessible to user writes.
- `tracebench` exports the trace, `tracecase` provides a small example, and `tracetest` tests the interface and boundaries.
- Validation checks sequence numbers, timestamps, state chains, at most one RUNNING process on the CPU, and the complete set of target PIDs.
- Each run has independent logs, parameters, and SHA-256 checksums for the source and run tools. The pre-change archive contains buildable source, and the corresponding metadata records its checksum. The actual manifest identifies source changes beyond the commit recorded by `HEAD`. [Source archive](results/pre-phase2-source.tar.gz), [Archive metadata](results/pre-phase2-metadata.json)

## Normal Workload Experiments

```sh
python3 phase/phase2/scripts/run.py
```

The runs used the same workload parameters as Phase 1 with `CPUS=1`. Each repetition started a fresh QEMU instance.

| Workload | Event counts for three runs | Complete target processes per run | Dropped events for three runs | PREEMPT events for three runs | Overall elapsed ticks within workload |
| --- | --- | --- | --- | --- | --- |
| cpu | 73, 73, 70 | 4 (target command + 3 workers) | 0, 0, 0 | 16, 16, 16 | 16, 16, 15 |
| sleep | 218, 218, 218 | 4 (target command + 3 workers) | 0, 0, 0 | 0, 0, 0 | 20, 20, 20 |
| mixed | 286, 284, 286 | 5 (target command + 4 workers) | 0, 0, 0 | 14, 13, 14 | 42, 42, 42 |

The controller has its own ATTACH record and is outside the complete target counts. PREEMPT counts observed timer-triggered yields. Determining how often a different process actually ran requires further trace analysis. Event counts and trace contents can vary between repetitions. Every worker's computation still passed the independent Phase 1 validation.

Selected `.csv`, `-meta.json`, and `-validation.json` files for each repetition are archived in `results/`. Raw command output and the full console are in the corresponding local `runs/` directory.

## Manual Verification and Interface Tests

The small example recorded 33 events and two new target processes, both with complete traces. The state sequences match fork, pause, exit, and wait. Sequence numbers and raw hardware times distinguish events within the same tick. [Manual verification table](results/manual-check.md)

The API tests cover capacity and batch bounds, invalid operations, repeated START and STOP, blocking CLEAR and reads while active, owner and other process permissions, bad pointers and cross-address-space-boundary `copyout` failures, rereading without consuming records, stability after STOP, reset through CLEAR, cleanup after owner death, the kill wakeup reason, overflow counts, and preservation of the consecutive prefix. [API test log](results/api-tests.log)

The deliberate overflow test set capacity to 4. It kept 4 records, dropped 17, and reported `attempted=21`. The exporter reported `complete=0`, and normal validation rejected the trace. The deliberate test passed because the failure was reported correctly.

## Tracing-Disabled Control and Overhead

The Phase 1 runner used the same kernel with tracing hooks but left tracing disabled. It ran each of the three workloads three times under run `20261117T004817Z-6714702f`. [Tracing-disabled summary](results/disabled-control-summary.csv), [Metadata](results/disabled-control-metadata.json)

These elapsed times have tick-level resolution and few repetitions, so they serve as a control only. The small observed differences are insufficient to estimate overhead. The tracing-enabled run also adds a `tracebench` wrapper process and control calls. Quantifying recording overhead requires controlled measurement boundaries, finer time resolution, and more repetitions. Phase 2 reported no overhead percentage.

## Upstream Regression

Regression run `20261117T004723Z-fdd696f2` executed `python3 phase/phase2/scripts/run.py --upstream-tests`.

- With tracing disabled by default, all 75 upstream user tests reported `ALL TESTS PASSED`, and the driver exited with status 0.
- With tracing continuously enabled, all 75 passed, and the target exited with status 0. The trace buffer overflowed, dropped 270030 records, and reported `complete=0`. Scheduling metrics require a complete trace.
- The kernel source SHA-256 checksums matched those from the final normal experiment. Subsequent changes strengthened host validation and user interface tests, leaving the kernel implementation as tested.

The tracing-enabled test summary omits only the incomplete 8192-line CSV prefix. The original full log and its SHA-256 checksum are preserved in the regression run directory. [Regression metadata](results/regression-metadata.json), [Full test log with tracing disabled](results/usertests-disabled.log), [Test summary with tracing enabled](results/usertests-enabled-summary.log)

`python3 -m unittest discover -s tests -v` ran all fifteen host tests, seven from Phase 1 and eight from Phase 2. [Host test log](results/host-tests.log)

Independent review found that validation needed to match every worker PID reported by the workload and verify its parent-child relationship. Checking only processes already present in the trace could miss an entire worker. A negative test now covers that case, and the follow-up review passed.

## Limits and Next Steps

- Formal acceptance covers `CPUS=1`. SMP tracing requires its own verification.
- The session covers the controller and subsequently created descendants. The controller's trace is partial at the observation boundary, and other system processes are outside the session.
- `time` is a hardware counter, and `ticks` is uptime. Trace hook timestamps include observation overhead and are approximate indicators of hardware switching boundaries.
- Export occurs after STOP, and the scheduling hot path avoids `printf`. Buffer updates still incur overhead.
- Response time, ready wait, CPU runtime, fairness, and new scheduling policies were deferred.
- The Phase 0 single-CPU crash log trigger remained unresolved, with its historical failure status preserved.
- The upstream RWX LOAD segment linker warnings remained in the build, with the link layout preserved.
- All changes were left in the workspace. The user's staging area was preserved, with no commits or pushes during this phase.

Phase 3 should first test its metrics against hand-calculated traces, then use the complete experiment data from this phase. Reject any trace with overflow or missing targets.
