# Phase 1: Repeatable Workloads for the Upstream Scheduler

Define three workloads with explicit parameters that can run repeatedly on the unmodified xv6 scheduler. These workloads provide input for later scheduling traces and algorithm comparisons.

This page records the Phase 1 configuration and acceptance results. Later phases added tracing hooks that can be disabled and retained the round-robin (RR) selection rule. For the latest scheduling traces and verification, see [Phase 2](../phase2/README.md).

Phase 4 added an optional priority vector, worker index and priority output, and a configuration acknowledgment (ACK) barrier. The original `argc=6` invocation remains valid. This runner explicitly selects RR. Use the Phase 4 runner to compare both policies on the current code. [Phase 4](../phase4/README.md)

## Tasks and Acceptance Criteria

- [x] CPU-bound workload. Multiple processes perform a fixed amount of computation without deliberately sleeping.
- [x] Sleep workload. Each worker sleeps for the specified number of ticks after each round of computation. This simulates waiting without performing disk I/O.
- [x] Mixed workload. Even-numbered workers compute continuously, and odd-numbered workers alternate between computation and sleep.
- [x] Pipe-based start barrier. The parent creates all workers before issuing start tokens.
- [x] Validate arguments and check process creation, communication, and exit errors. Reject a run if any child fails.
- [x] Workers keep their measurement intervals free of output. The parent prints after collecting all results and waiting for the workers to exit.
- [x] Support configurable runs and repetitions, and retain source checksums and the full console log.
- [x] Run integration tests in QEMU to verify repetitions, roles, computation checksums, and minimum sleep times.
- [x] Run each default workload three times and complete the full upstream `usertests` regression. See the report for actual results.

Acceptance requires every expected worker to complete, all exit checks to pass, and the checksums to match the fixed amount of work. The elapsed time for sleeping workers must be at least the total number of requested sleep ticks. The script must preserve evidence of failures. Acceptance depends on these behaviors without a performance target for any mode.

## Source and Parameters

- The xv6 benchmark program is [user/schedbench.c](../../user/schedbench.c).
- The root Makefile adds `_schedbench` to `UPROGS`. The kernel remains unchanged in Phase 1.
- The host runner is [scripts/run.py](scripts/run.py).
- The default configuration is [configs/suite.json](configs/suite.json).

Run these examples in the xv6 shell.

```text
schedbench MODE WORKERS ROUNDS WORK SLEEP_TICKS
schedbench cpu 3 100 2000000 0
schedbench sleep 3 10 200000 2
schedbench mixed 4 20 10000000 2
```

| Parameter | Meaning and range |
| --- | --- |
| MODE | `cpu`, `sleep`, or `mixed` |
| WORKERS | 1–8, with at least 2 for `mixed` |
| ROUNDS | 1–1000 rounds per worker |
| WORK | 1–10000000 computation iterations per round |
| SLEEP_TICKS | 0–100. Use 0 for `cpu` and a value greater than 0 for `sleep` or `mixed`. |

The calculation uses a fixed-seed unsigned recurrence. Each worker performs `ROUNDS × WORK` iterations, and `volatile` prevents the compiler from optimizing away the computation. The checksum verifies completion of the fixed computation. Large parameters can take a long time. The host timeout defaults to 120 seconds per workload command and can be adjusted with `--timeout`.

The start barrier ensures that every process exists before work begins. Each worker reads a start token from the pipe and runs when the upstream scheduler selects it, which may be on different ticks.

## Running from Ubuntu

```sh
# Run each workload three times with the default CPUS=1
python3 phase/phase1/scripts/run.py

# Also verify that xv6 rejects invalid arguments
python3 phase/phase1/scripts/run.py --verify-inputs

# Run the full upstream usertests suite on the same source snapshot
python3 phase/phase1/scripts/run.py --verify-inputs --upstream-tests

# Specify a JSON configuration
python3 phase/phase1/scripts/run.py --config phase/phase1/configs/suite.json --timeout 180
```

The host configuration requires `CPUS=1`. Each repetition starts a fresh QEMU instance using the disk image built for the run. Workloads do not write files. The runner copies and builds the source once, preserving the current workspace disk image. To verify that a locally modified kernel still uses the upstream RR selection rule, check the source manifest and the diff against the baseline.

## Reading the Results

- `runs/<run-id>/metadata.json` contains the configuration, source and runner checksums, Git status, tool versions, overall status, and failure reasons.
- `console.log` preserves every boot, command, worker line, and success or error marker.
- `summary.csv` gives the overall `elapsed_ticks` for every workload repetition.
- `workers.csv` gives each worker's role, elapsed time, and computation checksum.
- `build.log` contains build output. With regression testing enabled, the run also produces `usertests.log`.
- The report and `results/` provide the acceptance results and selected CSV files. [report.md](report.md)

`elapsed_ticks` measures elapsed wall-clock time. Each worker reads uptime after receiving its token and again after finishing computation and sleep. Overall time starts before the parent issues the tokens and ends after it collects the results and waits for all workers to exit. These intervals include queueing, sleep, and system calls, and start after the fork stage.

Phase 1 has no tracing, so these measurements cannot establish precise first response, ready wait, switch counts, or fairness. The defaults establish the workloads with different amounts of work in CPU, sleep, and mixed modes. Comparing total elapsed time across these modes cannot rank algorithms. Times retain the original tick units, and a short task may show 0 ticks. Statistical conclusions require more than one result. Phase 5 compares the algorithms using the same workloads and tracing method, with more repetitions.
