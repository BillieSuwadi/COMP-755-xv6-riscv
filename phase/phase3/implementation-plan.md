# Phase 3 Implementation Plan

> The session followed the executing-plans workflow. Failing tests came first, followed by implementation, verification-before-completion, and requesting-code-review. The user authorized work within the established phase scope.

The goal is to generate hand-verifiable metrics and the first round-robin (RR) timelines from validated traces.

`trace_dataset.py` loads and validates input strictly, `metrics.py` reconstructs state intervals, `visualize.py` plots the results, and the phase entry point runs and archives batch evaluations.

The implementation uses the Python standard library and the installed Matplotlib package. Collection reuses the Phase 2 QEMU tools. [Specification](design.md)

## Global Constraints

- Keep changes outside `kernel/`, `user/`, `Makefile`, and the Phase 2 ABI.
- Preserve the user's staged changes and project planning files. The authorized workflow for the original phase ended with local changes.
- Keep the two time units separate and reject overflow, failed commands, and incomplete data.
- Exclude the controller boundary from complete lifecycle calculations. Use a fixed worker population for shares and Jain's index.
- Defer formal cross-policy comparisons, five or more repetitions, and LLM work to later phases.

## Review Focus

- Compute waiting directly and partition setup and sleep separately. Turnaround minus runtime includes all three.
- Accept zero-duration intervals on the same tick. Return null for a zero denominator so output stays free of NaN and Infinity.
- Check entry-point rejection for an entirely missing worker, forged identities, and invalid metadata.
- Distinguish switch edges from PID changes and make the throughput units and scope of the fairness metric explicit.
- Hash the CSV, metadata, source files, and analyzer. Failed runs must be free of success markers and complete metrics tables.

## Task 1: Failing Tests and Hand-Calculated Examples

Files include `tests/test_phase3.py` and `phase/phase3/fixtures/`.

- [x] Add a failing CLI test for the missing entry point and literal lifecycle expectations for immediate runs, delays, preemption, sleep, and overlapping processes.
- [x] Test malformed input, missing lifecycle boundaries, zero durations, shares, and switch counts.

## Task 2: Parsing and Metrics

Files include `tools/trace_dataset.py` and `tools/metrics.py`.

- [x] Revalidate inputs against the Phase 2 contract and cross-check the source configuration and independent target list.
- [x] Reconstruct intervals, calculate metrics in both units, and verify the partition identity.
- [x] Calculate population shares, Jain's index, throughput, and long ready wait alerts using explicit definitions.

## Task 3: Runs, Plots, and Evaluation

Files include `tools/visualize.py`, `phase/phase3/scripts/run.py`, and `phase/phase3/configs/suite.json`.

- [x] Give each run a separate directory with input copies and hashes, and output `process_metrics`, `experiment_summary`, and `intervals`.
- [x] Render Matplotlib timelines in PNG and SVG. Suppress metrics for invalid data.
- [x] Analyze the 10 archived traces, capture and analyze another set of real traces, and reject intentional overflow.

## Task 4: Full Verification, Independent Review, and Report

- [x] Run the full `unittest` suite, including the existing real QEMU tests, and fix material findings from review.
- [x] Save manual checks, the RR table, plots, and an explanation of results. Update navigation and acceptance status.
- [x] Verify that the kernel and user programs remain intact and document the known limitations.

## Execution Notes

- Work proceeded on the current feature branch and in the existing workspace under the authorization already given for the phase.
- The metric definitions were implementation choices documented in this phase.

## Final Execution Notes

- **Task 1 complete.** Initial failures captured the missing entry point and modules. The hand-calculated fixtures set explicit expectations. All 33 tests eventually passed.
- **Task 2 complete.** The implementation sums intervals directly in both time units. All 41 manual assertions and the checks for population denominators and zero denominators passed.
- **Task 3 complete.** Both the 10 archived and 10 newly captured real traces were revalidated and analyzed. Each set produced metrics for 41 complete targets, an RR table, and four timelines in PNG and SVG. The overflowing data was rejected.
- **Task 4 complete.** Independent review identified and led to fixes for truncation at a CSV end marker, lenient handling of unclosed quotes at EOF, and premature publication on a late plotting failure. Each regression test failed before its fix and passed afterward. Follow-up review found no remaining material issues. The report, curated inputs, hashes, hand-check tables, and plots were archived.
- **Decision.** The 75-test native regression suite was outside the changes in this phase. Evidence for native behavior came from comparing SHA-256 hashes file by file, capturing new QEMU traces, and rerunning existing integration tests. The upstream regression remains a historical Phase 2 result.
- **Decision.** The shared `trace_format.py` module provides strict whole-file CSV parsing while preserving the Phase 2 console interface. Metrics are staged and published after generation succeeds so invalid trailing data or a late failure cannot leave complete-looking tables.
- **Decision.** Keep `time` in raw counts. Interpret long wait alerts and cumulative Jain's index within their defined scopes. Starvation and fairness during scheduling require further evidence.
