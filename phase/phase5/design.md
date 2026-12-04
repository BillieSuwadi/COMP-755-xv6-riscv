# Phase 5 Repeated Comparison Method

Use the fixed Phase 4 native implementation to run the same workloads serially under round-robin (RR) and static priority. Preserve individual measurements, ranges, charts, and reproducible conclusions. Retain the kernel, user workloads, scheduling rules, and ABI as implemented in Phase 4. Aging and LLM analysis are outside the scope of this phase.

## Experiment Protocol

- Use `CPUS=1) and the Phase 4 parameters and priorities for the `equal`, `cpu`, `sleep`, `mixed`, and `pressure` scenarios.
- By default, run six repetitions per scenario and policy, for 60 measured runs and 30 pairs. Formal configurations require at least five repetitions. Six repetitions allow exactly three RR-first and three static-priority-first runs per scenario.
- Shuffle the scenario order in each round using fixed seed 20261118. Run the two policies for the same scenario and round consecutively, alternating the starting policy each round. Save the complete `order.json` before execution and follow that order throughout.
- Build both policies in advance from the same frozen source copy. Query the running policy and API before collection. Keep compilation and other tests outside the collection window.
- Run one rehearsal per policy on the first configured scenario and exclude it from the statistics. It verifies the full pipeline. Every measurement starts a new QEMU instance with a byte-identical pristine `fs.img`, so each guest starts cold.
- Wait a fixed 0.25 seconds between runs. Use a workspace-specific interprocess lock and one controlled QEMU instance during measurement. If another `qemu-system-riscv64` process is visible, collection fails and leaves the user's process running.
- Record UTC start and end times, order, image and kernel hashes, Python and tool versions, visible external QEMU processes, and samples from load averages and `/proc/stat`. Monitoring is best effort and scoped to visible processes. Retain slow runs regardless of the monitored load.

## Validation, Failures, and Versioning

Register the full attempt ledger before taking the exclusive lock and rerunning all host tests. The `--preflight-tests` path holds the same reservation. Only explicitly allowed smoke-test subprocesses can inherit the locked file descriptor. Other normal entry points are blocked before they start any tests. Build, rehearse, and measure only after preflight finishes. Keep integration tests outside formal collection.

Run the Phase 4 integrity checks, compare priorities across configuration, reports, and traces, and verify candidate selection rules and metrics for each trace. Valid data has `dropped=0`. Keep the outcome, failure reason, and raw console output for every planned run. Failed runs are retained without automatic retries, replacements, or silent exclusions. If any planned run fails to complete successfully, mark the batch `failed` and retain diagnostics and valid individual runs. Publish complete statistics only for a successful batch. Smoke runs may use fewer repetitions and are marked `metadata.formal=false`, limiting them to diagnostics.

Record host source hashes before importing project Python modules and check them before and after preflight. This ensures the recorded hashes describe the loaded code even if files are edited during testing. Freeze native sources, run and analysis tools, configuration, and earlier-phase test inputs with SHA-256 and save the entire source bundle. The hashes identify uncommitted work independently of `HEAD`. Preserve the user's staging area and verify that the source has stayed consistent after measurement.

## Metrics and Statistical Units

Retain Phase 3's `time` and `ticks` units, partition identities, worker population, and definition of context-switch edges. Response is the first RUN minus CREATE. It measures startup and often precedes the worker's priority setting.

Add worker WAKE-to-next-RUN delay. Pair events one by one using the full state chain, including gate, pause, and other kernel waits as well as KILL-related wakeups. The measure spans multiple forms of waiting. Store `null` when no wakeup was observed. Aggregate within each run before calculating statistics across the six runs, which remain the independent experimental units.

- The per-run table records mean worker wait, turnaround, observed runtime, sleep, and startup response, plus longest individual ready wait, scheduling edges, Jain's index, throughput, long-wait counts, and wake-to-run delay.
- The grouped table records `n`, `missing`, mean, median, sample standard deviation (`ddof=1`), minimum, and maximum for each scenario and policy. For `n=1`, the standard deviation is `null`.
- The paired table records raw `PRIORITY−RR` differences and their distribution for each matching scenario and round. Include only matched observations. Use six runs to describe the observed differences and leave significance or general performance claims outside the conclusions.
- For priority and role groups, first calculate the corresponding worker means within a run, then aggregate across runs to avoid pseudoreplication.
- Cumulative lifetime shares and Jain's index describe aggregate allocation. Fairness over time requires examining when processes get CPU time. Mean waits can fall while low-priority tail waits rise. A long-wait alert flags a finite observation, and assessing indefinite starvation requires a different workload.

## Charts and Deliverables

Matplotlib produces comparison plots for wait, turnaround, longest wait, and wake-to-run delay, with every run shown. The ten timelines cover the five scenarios and two policies in the first round, selected in advance. Keep raw CSVs, metadata, independent worker identity and priority evidence, per-run, grouped, paired, and per-priority tables, monitoring records, the failure ledger, the source bundle, the method, and the report. New runs preserve `results/` by default.

Separate collection from analysis. Finish serial measurements before analyzing or plotting, and publish the full summary only if every step succeeds. A plotting failure must prevent publication of a summary that appears complete. Phase 0's crash limitations remain, and acceptance excludes aging and SMP.
