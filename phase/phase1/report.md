# Phase 1 Verification Report

Verification took place on 2026-11-16. This phase implements parameterized workloads for the upstream scheduler. Tracing and new scheduling algorithms are outside its scope.

## Completed Work

- The xv6 program `user/schedbench.c` provides `cpu`, `sleep`, and `mixed` modes.
- The host runner supports configuration, independent result directories, logs, metadata, CSV output, parameter validation, child exit checks, and cleanup on timeout.
- Workers use a pipe-based start barrier. The parent prints after all workers complete, keeping frequent terminal output outside the measurement interval.
- Each worker checksum is checked independently against the expected linear congruential generator (LCG) result for the requested iteration count. This catches errors even when all workers report the same checksum.
- The kernel files match the baseline tag. The Makefile change adds only the user program's build entry.

## Runs and Evidence

The final default configuration used run `20261116T233014Z-cc30a94d`.

```sh
python3 phase/phase1/scripts/run.py --verify-inputs
```

The host runner exited with status 0 using `CPUS=1`. Each of the three workloads passed all three repetitions, for nine passes total. Each repetition started a fresh QEMU instance.
[Configuration, tool versions, and source checksums](results/metadata.json), [Overall results](results/summary.csv), [Worker results](results/workers.csv), [Raw console log](results/console.log)

| Workload | Overall elapsed time for three runs (ticks) | Description |
| --- | --- | --- |
| cpu | 15, 15, 15 | Multiple CPU-bound workers complete a fixed computation. |
| sleep | 20, 20, 20 | Each worker sleeps ten times, for two ticks each, after computation. |
| mixed | 42, 42, 42 | Two CPU-bound workers run alongside two workers that alternate between computation and sleep. |

The modes perform different amounts of work, which prevents a performance ranking of the modes or algorithms from this table. Three identical readings leave jitter and fairness of CPU allocation untested.

The full upstream regression used run `20261116T232532Z-a370aca1`.

```sh
python3 phase/phase1/scripts/run.py --verify-inputs --upstream-tests
```

This source snapshot included `schedbench` and its Makefile entry. The full set of 75 upstream user tests reported `ALL TESTS PASSED`, and the driver exited with status 0. Subsequent fixes strengthened only the host result validation and failure log archiving. The C workload and kernel remained the same. The final default rerun and the added regression tests cover those host changes. [Regression metadata](results/regression-metadata.json), [Upstream test log](results/usertests.log)

## Automated Verification

```sh
python3 -m unittest discover -s tests -v
```

All 7 tests passed. In QEMU, the tests ran each of the three small workloads twice and checked computation checksums and minimum sleep times. They rejected invalid configuration and xv6 arguments, impossible durations, and matching but incorrect computation results. They also verified that external command failures and timeouts preserve logs, and that the full failure console from the upstream driver is archived before the temporary directory is deleted.

Independent review found two issues. The tests reproduced both before the fixes were applied and then passed with the corrections. The runner now archives `test-xv6.out` on failure and verifies each checksum against the requested work.

## Scope and Open Issues

- `elapsed_ticks` includes waiting, sleep, and system calls. The overall time also includes token distribution, result collection, and waiting for processes to exit. Measurement starts after the forks.
- Worker timing starts after receipt of the start token. This timestamp measures neither process creation nor first response.
- Precise CPU runtime, ready wait, context switches, and fairness are outside the available measurements.
- The upstream RWX LOAD segment warnings remain in the build output. The upstream link layout is unchanged.
- The Phase 0 single-CPU crash log trigger remained unresolved. This phase did not rerun the crash test.
- At the time of this report, the code changes were uncommitted, so `HEAD` identified only the base commit. The SHA-256 manifest in the run metadata identifies the source used for the build.
- Phases 2–7 were still pending. The next step was to design and validate the scheduling event model before analyzing metrics.
