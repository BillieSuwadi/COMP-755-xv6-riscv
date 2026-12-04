# Phase 0–1 Implementation Plan

> This historical plan was executed in order using the executing-plans
> workflow, test-driven development, and a final independent review.

The goal was to organize experiment tasks, scripts, configurations, and
evidence by phase. The first two phases provide a repeatable upstream baseline
check and three workload types for the round-robin (RR) scheduler.

Kernel and user programs stay in their original locations. Shared host tools
live in `tools/`, and phase-specific scripts live in `phase/`. Each run builds
and starts xv6 from a temporary source copy to preserve the current image.

The implementation uses xv6 C, the Python 3 standard library, GNU Make, RISC-V
GCC, and QEMU. The [project plan](../project_plan.md) and the agreed
[`phase/` layout](../Project_structure.md) describe the original requirements.

## Global constraints

- Preserve the kernel, scheduler, system calls, and upstream test script.
- Preserve the user's working-tree and staged changes to `project_plan.md`.
  Leave committing and pushing to the user for this implementation.
- Build Phase 0 from the upstream source tagged `baseline-xv6-verified` and
  Phase 1 from the current workspace source.
- Reserve CPU runtime, ready wait, first-response time, and fairness
  measurements for later phases.

## Review focus

- Log script failures, timeouts, and early QEMU exits. Return a nonzero status
  and clean up the running processes.
- Reject invalid parameters and propagate child-process failures.
- Use a unique directory for each run and record source checksums,
  configuration, versions, and run status.
- Preserve the known Phase 0 failure and record single-CPU and three-CPU
  outcomes separately.
- Start the workers together, ensure the compiler cannot optimize away the
  benchmark work, and avoid frequent output during measurement.

## Task 1. Host execution and artifact archiving

Files include `tools/xv6_runner.py` and `tests/test_phase_runners.py`.
`Run` manages results directories and commands. `Qemu` manages startup,
guest commands, timeouts, and cleanup. `snapshot` copies the build inputs.

- [x] Write an end-to-end test for a small Phase 1 workload that checks
  repetitions, worker count, success markers, and metadata. Confirm it fails
  when the runner is missing.
- [x] Implement unique run directories, command logs, timeout cleanup, source
  snapshots, and QEMU control.
- [x] Test invalid configurations, failing commands, and preservation of
  timeout evidence.

## Task 2. Phase 0 archiving and revalidation

Files include `phase/phase0/{README.md,report.md,scripts/run.py,runs/,results/}`
and `docs/phase0-validation.md`.

```text
python3 phase/phase0/scripts/run.py --suite smoke|usertests|crash|all --cpus N
```

- [x] Archive the existing raw logs. Document their source and mark unknown
  fields without fabricating historical metadata.
- [x] Implement export from the upstream tag, tool checks, a clean build, a
  single-CPU boot, and `forktest`. Allow the full upstream suites to be selected.
- [x] Run the smoke suite and the full `usertests`. Archive the existing crash
  results and keep the issue open for investigation.

## Task 3. Phase 1 workloads and runs

Files include `user/schedbench.c`, `Makefile`, and
`phase/phase1/{README.md,report.md,configs/suite.json,scripts/run.py}`.
The guest command is `schedbench MODE WORKERS ROUNDS WORK SLEEP_TICKS`, with
`MODE` set to `cpu`, `sleep`, or `mixed`. The host runner accepts
`--config PATH` and `--verify-inputs`.

- [x] Implement one parameterized driver with a pipe as the start barrier.
  Have the parent collect and print results together. Check `fork`, `pipe`,
  `read`, `write`, and `wait` results.
- [x] Implement configuration for all three workloads, repeated runs,
  parameter validation, CSV summaries, and parsing of complete output.
- [x] Run the end-to-end tests, the default repeated experiments, and the
  upstream regression suite.

## Task 4. Navigation and reports

Files include `phase/README.md`, `phase/phase{0,1}/README.md`,
`phase/phase{0,1}/report.md`, and `.gitignore`.

- [x] Document the task checklists, run commands, acceptance criteria, source
  locations, and limits of the results.
- [x] Add navigation for the then-unimplemented Phases 2–7 and create artifact
  directories as needed.
- [x] Review independently, fix important issues, run the final checks, and
  report the evidence.

## Implementation decisions

- The user approved the directory layout and implementation in the current
  workspace, without an additional worktree.
- The working changes were left available for review while preserving the
  user's staged edits.
- A single parameterized xv6 program reduced duplication, with separate
  configuration and validation for each workload mode.

## Execution record

- **Task 1 complete.** The first end-to-end test failed because the entry point
  was missing. It subsequently passed with real QEMU. Failure and timeout
  paths also have tests.
- **Task 2 complete.** The historical logs were archived. All 75 upstream
  `usertests` passed on revalidation, and the final smoke run passed. The
  single-CPU crash investigation remained open in Phase 0.
- **Task 3 complete.** All three workloads passed three default repetitions
  apiece. The full upstream `usertests` passed after adding the workloads.
- **Task 4 complete.** The navigation, configuration, reports, and selected
  evidence were saved. Two P2 findings from independent review were fixed.
  Seven tests passed, and the follow-up review found no remaining important
  issues.
- The original crash failure was retained as historical evidence. This work
  archived it and provided a reproduction entry point, with diagnosis reserved
  for a separate task.
- The Phase 1 pilot prompted longer default parameters so the CPU workload
  spans several ticks. The final configuration was archived with the results.
