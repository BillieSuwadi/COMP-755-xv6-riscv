# Phase 5 Implementation Plan

> The user authorized proceeding with the established goal using `writing-plans`, `executing-plans`, TDD, `verification-before-completion`, and `requesting-code-review`.

**Goal** Run reproducible, serial, order-balanced comparisons of round-robin (RR) and static priority and analyze variability.

**Architecture** `experiment_stats.py` handles ordering and grouped statistics. `host_observer.py` samples visible interference and enforces exclusive access. The phase runner reuses Phase 4 validation and Phase 3 metrics, then plots and publishes after collection.

**Tech Stack** Python standard library, installed Matplotlib, and the existing xv6 toolchain and QEMU.

[Experiment protocol](design.md)

## Global Constraints

- Match the final Phase 4 native source hashes. Preserve the user's files and staging area. This phase ends before any commit or push.
- Use `CPUS=1`. The default is six repetitions and 60 total measurements. Formal configurations require at least five repetitions. Use a fixed seed, keep each pair adjacent, and balance the policy order within each scenario.
- Run tests, builds, API checks, and rehearsals before measurements. Run QEMU serially. Retain failed runs without automatic replacements and keep all measurements regardless of their performance.
- Use raw CSR counts and ticks. Measure startup response and observed WAKE delay separately. Each run is an independent sample.

## Review Focus

- Handle pairing, sample counts, `ddof=1`, missing values, and zero denominators correctly.
- Restore the same initial disk for each run, set the policy explicitly, and retain raw outputs and hashes for sources and tools.
- Apply thresholds, calculate statistics, and generate plots after measurement. Follow the planned collection protocol regardless of observed performance.
- Verify locking, detection of visible QEMU instances, and monitoring scope. Keep ledger entries for failed and unstarted runs, and publish summaries only for successful batches.
- Limit conclusions to what Jain's index, small-sample averages, finite waits, and startup-inclusive response can support.

## Task 1 — Method and Failure Tests

- [x] Test seeded order, order balance, statistics and paired differences against known values, WAKE pairing, invalid data, and end-to-end smoke failures.

## Task 2 — Tools and Collection Entry Point

- [x] Implement the ordering and statistics module and the host monitoring and locking module.
- [x] Freeze and validate Phase 4 sources, build both images, check APIs, rehearse, measure serially, and retain the failure ledger.

## Task 3 — Post-Processing and Formal Experiment

- [x] Aggregate by run, calculate paired differences, and produce tables by priority and role. Complete all plotting before publication.
- [x] Finish the full test suite before the formal capture. Perform the default 60 formal measurements and verify sources, images, and monitoring.

## Task 4 — Independent Review and Report

- [x] Review and address important findings and recalculate from existing data without running QEMU during formal collection.
- [x] Report individual values, variability, timelines, trade-offs, and limitations. Archive the source bundle and report and update navigation.

## Execution Record

- Six repetitions give a strict 3/3 order balance per scenario while retaining the five Phase 4 workloads.
- The source bundle and hashes freeze the experiment version while preserving the uncommitted work. The runner creates no automatic commit.
- The initial 7 tests were RED because modules or entry points were missing. All 7 passed after implementation. A new failure-path test first confirmed that `collect_trials` was missing. The test was rerun after the serial loop was extracted into that function.
- Interface checks confirmed that order entries pair by case and repetition and summaries use the run as the unit. The WORKER report gives index, priority, and role. The trace independently verifies PID and priority, and post-processing reuses Phase 3 metrics.
- Independent review found 5 Important and 0 Critical issues. Six new regression tests reproduced the issues before a single round of fixes. The lock now covers preflight and allows the intended file descriptor inheritance. A complete `not_started` ledger exists before tool or test failures. Deferred checks record each failed trial and continue checking the others. Startup host identity is verified. The source bundle includes the earlier-phase inputs required by tests. All 6 regression tests passed, followed by a rerun of the full suite and formal matrix.
- The final review deferred a minor finding about monitoring coverage. Monitoring detects `qemu-system-riscv64` only. The project uses an RV64 guest, and the documentation states the scope.
- The final review recorded that the formal results and report were still incomplete. After final capture, the author checked each raw output, table, and hash. Omissions in these checks would affect the credibility of the conclusions, so the per-run evidence was retained for further checks.
- The first batch, `20261118T224333Z-5c590984`, had 60 valid runs out of 60 and was retained as pre-fix history. The final report uses the post-fix batch as its six-run sample per group.
- The final batch, `20261118T225119Z-3758ce93`, passed 56 of 56 preflight tests and completed 60 of 60 formal runs with 10,027 events, 180 worker observations, 240 targets, and zero drops. All trials started from the same disk, sources stayed consistent, and 2,160 samples detected no visible external RV64 QEMU instance.
- The fixes covered all 5 Important findings. All 6 `ReviewRegressionTests` went from RED to GREEN, and the final suite passed 56 of 56 tests. The review record ends with that single round of fixes.
- The author verified consistency across all raw outputs, CSVs, metadata, identities, rules, and metrics. Independent recalculation of the `n=6` statistics and paired differences matched. The archive contains 10 first-round timelines and 4 distribution plots in both PNG and SVG. SHA-256 was checked for every source bundle file. Results were archived in `results/` and phase navigation was updated while preserving the user's staging area.
