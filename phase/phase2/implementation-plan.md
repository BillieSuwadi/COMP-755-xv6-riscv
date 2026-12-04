# Phase 2 Implementation Plan

> The session uses executing-plans, test-driven development (TDD), verification-before-completion, and a final review through requesting-code-review. The user asked to continue implementation with the agreed goals.

**Goal** — Record scheduling events within an experiment on the upstream round-robin (RR) scheduler, export them safely, and provide repeatable verification.
**Architecture** — Use a bounded buffer in `kernel/trace.c`, state-transition hooks in `proc.c`, three system calls, export from `user/tracebench.c`, and trace integrity checks in `tools/trace_format.py`.
**Tech stack** — xv6 C on RISC-V, the Python standard library, and QEMU.
**Specification** — [design.md](design.md)

## Global Constraints

- Preserve scheduler selection, priority, and sleep/wakeup semantics. Disable tracing by default.
- Preserve the user's `project_plan.md`, `Project_structure.md`, `.idea`, and their staging state. Leave commits and pushes to the user.
- Use `CPUS=1`, a default buffer capacity of 8192, and read batches of at most 8. Drop new events on overflow and reject the resulting trace in normal analysis.
- Preserve the Phase 1 source snapshot and existing results. Use the actual source snapshot to identify runs that include uncommitted changes.

## Review Focus

- Check the lock order for the process state lock, trace lock, and `tickslock`. Release all new locks before `sched` and `copyout`.
- Check ownership for CLEAR, START, STOP, and reads, along with restart, bad pointers, out-of-bounds batches, and owner death.
- Check ordering within one tick, complete lifecycles, correct handling of a canceled sleep, and recording of kill-triggered wakeups.
- Preserve overflow evidence and flag it as incomplete.
- Keep `printf` and allocation out of the hot path, defer export until STOP, and preserve actual regression evidence.

## Task 1: Failing Tests and Export Contract

Files — `tests/test_phase2.py` and `tools/trace_format.py`.

- [x] Verify that the real QEMU integration test fails initially because the runner is missing.
- [x] Use hand-built traces to validate a correct chain and reject missing sequence numbers, invalid states, and overflow.

## Task 2: Kernel Tracing and System Calls

Files — `kernel/{trace.h,trace.c,proc.h,proc.c,main.c,trap.c,defs.h,syscall.h,syscall.c}`, `user/{user.h,usys.pl}`, and `Makefile`.

- [x] Implement `trace_ctl`, `trace_info`, and `trace_read`. Return -1 for all errors without consuming records.
- [x] Record lifecycles and actual state transitions while preserving RR selection.
- [x] Release ownership on owner exit and keep session generations distinct.

## Task 3: User-Space Export and Interface Tests

Files — `user/{tracebench.c,tracecase.c,tracetest.c}`.

- [x] Test interface invariants, and provide a small example whose events can be checked one by one.
- [x] Print CSV only after STOP. Explicitly fail on child command failure or overflow.

## Task 4: Host Experiments and Regression

Files — `phase/phase2/{scripts/run.py,configs/suite.json}`.

- [x] Build, run, archive, and validate independently. Cover the small example, all three workloads, and deliberate overflow.
- [x] Run each workload three times. Run the full upstream user tests with tracing disabled and enabled. The regression checks functional stability, and overflow is expected with tracing enabled.
- [x] Pass the full host test suite and reuse Phase 1 workload validation.

## Task 5: Report and Independent Review

- [x] Write the README checklist, interface, and run instructions. Archive the report, selected traces, manual verification table, and summary results.
- [x] Review independently, correct significant issues, verify the fixes, and report the actual passes and limits.

## Execution Record

- Archived `pre-phase2-source.tar.gz` and source SHA-256 checksums before changing the kernel, preserving the user's uncommitted work.
- Used the existing feature branch and workspace, with no additional worktree.

- Task 1 complete. Recorded the missing-runner failure first, then added a hand-calculated trace and invalid-data tests.
- Task 2 complete. Implemented the bounded buffer, system calls, state transitions, and lock ordering. Kernel SHA-256 checksums matched between the final experiment and both regression conditions.
- Task 3 complete. Safe export, the manual example, and user interface boundary tests passed. Added tests for kill-triggered wakeups, boundary-crossing `copyout`, and unauthorized access after STOP.
- Task 4 complete. The final run produced 10 complete traces and correctly rejected the deliberately overflowing trace. Each default workload ran three times. All 75 upstream tests passed with tracing disabled and enabled. The expected overflow with tracing enabled leaves that regression as evidence of functional stability only.
- Task 5 complete. Archived the report, selected CSVs, manual verification table, and navigation. Independent review identified missing checks for complete worker lifecycles. The fix passed follow-up review, and all fifteen host tests passed.
- The user's staging area was preserved, with automatic commits left out of both Phase 1 and Phase 2. The pre-change source archive and the actual source SHA-256 checksums identify the experiment inputs.
- The full upstream user tests with tracing enabled perform nested fork and kill operations and produce many events. Acceptance covers the upstream test pass and exported metadata. The overflow makes the trace unsuitable for scheduling metrics.
