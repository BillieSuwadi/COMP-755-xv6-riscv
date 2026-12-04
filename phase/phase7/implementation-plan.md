# Phase 7 Implementation Plan

**Goal** Verify whether aging reduces long waits under static priority scheduling and quantify the costs.

[Experiment method](design.md)

- [x] Implement ready ticks, effective priority, and a separate `AGING` build option in the kernel.
- [x] Extend trace rule checks, ordering for three policies, and paired summaries while retaining support for historical data.
- [x] Run the host tests, API checks for all three policies, and upstream xv6 user tests.
- [x] Collect 90 traces, compare low-priority tail waits and high-priority costs, then verify and archive the results.

The formal batch completed 90 of 90 runs, and each policy passed 75 upstream xv6 user tests. After review fixes, all 65 host tests passed and recalculation succeeded across all traces. [Report](report.md)
