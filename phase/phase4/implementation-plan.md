# Phase 4 Implementation Plan

> The session followed executing-plans, TDD, verification-before-completion, and requesting-code-review. The user authorized work within the established phase scope.

The goal is to preserve round-robin (RR), implement and verify static priority scheduling, and compare matched workloads using the same tracing method.

Select the policy at build time, store priority on each process, add system calls and a scheduling branch, record actual values in schema 2, reuse the Phase 3 metrics, and use the phase runner for rule validation and comparison.

The implementation uses xv6 C, the Python standard library, Matplotlib, and QEMU. [Specification](design.md)

## Global Constraints

- Use `CPUS=1` and priorities from 0 to 31, with smaller values favored and default 16. Inherit at fork, preserve across exec, rotate among equals, retain timer preemption, and keep priorities static.
- Keep RR as the default. Preserve historical results and the user's planning files and staged content. The authorized workflow for the original phase ended with local changes.
- Maintain trace v1 read support. Keep the same fields in v2, record actual policy and priority, and add the PRIORITY event with USER as the reason.
- Compare the same workload version, parameters, priority configuration, and tracing logic.

## Review Focus

- Verify the process table's first slot cannot monopolize selections at equal priority and that a switch holds only the required lock.
- A build parameter change must trigger recompilation, while the startup and upstream test drivers must preserve the requested policy.
- Release the barrier after every worker finishes configuration. Verify worker index, priority, PID, and trace completeness.
- A PRIORITY event only splits a running interval. Preserve compatibility with old data and count switches from actual scheduling events.
- Use finite pressure and long waits as evidence of delay. Retain all failures and overflows and exclude them from normal results.

## Task 1: Tests and Baseline Archive

- [x] Save the buildable source and SHA-256 hashes before modifying it.
- [x] Write a failing real QEMU end-to-end test and manual negative cases for incorrect priority changes and selections.

## Task 2: Kernel and Protocol

- [x] Add `kernel/sched.h`, the process field, scheduler branch, three current-process APIs, and the Makefile policy stamp.
- [x] Add the schema 2 PRIORITY event and actual priority to the export, and support validation and metrics for v1 and v2.

## Task 3: Workloads and Rule Acceptance

- [x] Add an optional `schedbench` priority vector, the ready ACK barrier, worker index and priority output, and host validation.
- [x] Use `schedtest` to verify the range, inheritance, exec, and isolation. Verify the highest-priority selection and equal-priority rotation using traces.

## Task 4: Experiments, Regression, and Report

- [x] Build both policies from the same source and run five scenarios three times for each. Produce a comparison table, plots, and evidence of long waits.
- [x] Run the full upstream xv6 user tests for both policies, additional PRIORITY regression with tracing enabled, and all host tests.
- [x] Complete independent review, fix findings, and archive the report and navigation.

## Execution Notes

- `pre-phase4-source.tar.gz` was saved before changes. All existing uncommitted work was preserved.

## Final Execution Notes

- **Task 1 complete.** The original source was archived. Negative tests for a missing entry point, unsupported protocol, mislabeled priority, and inconsistent priority failed before the fixes.
- **Task 2 complete.** The static priority selection, circular cursor for equal priorities, three current-process APIs, build stamp, and schema 2 were implemented. RR and schema 1 read support were retained.
- **Task 3 complete.** The ACK barrier and cross-checks between independent WORKER announcements and traces were added. Evidence covers the API range, inheritance, exec, isolation, timer preemption, rotation, low-priority delay, and wakeup followed by the next scheduling decision.
- **Task 4 complete.** The final matrix contains 30 complete traces and 120 targets. Each policy passed all 75 upstream xv6 user tests. PRIORITY also passed all 75 with tracing enabled and produced the expected overflow, which excluded that trace from metrics. All 39 host tests passed. Independent review findings were fixed and passed follow-up review.
- **Decision.** After the old regression logs moved, a curated relocation map recorded their destinations, the original metadata was preserved, and the new runner was fixed to use the correct references.
- **Decision.** PRIORITY uses static priorities and reschedules at the timer or the next scheduling point. Acceptance covered only the documented rules and `CPUS=1`.
- **Decision.** Other host validation ran during collection, and the results were used for initial validation only. Formal statistics with more repetitions were deferred to Phase 5. Means and Jain's index describe this data set.
