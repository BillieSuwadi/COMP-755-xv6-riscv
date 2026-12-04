# Phase 4: Priority Scheduling

Phase 4 retains round-robin (RR), implements static priority scheduling with explicit rules, and compares the policies using the same workloads, priority vectors, and tracing method. [Design](design.md) · [Acceptance report](report.md)

## Task Checklist

- [x] Document the default, range, priority order, inheritance, exec behavior, round-robin tie handling, preemption, when changes take effect, and the absence of aging.
- [x] Add RR and PRIORITY build selection, verify actual kernel policy switches, and retain RR as the default.
- [x] Test the current process's set and get priority calls, policy query, and boundary behavior.
- [x] Record actual policy, priority, and priority changes in trace schema 2 while preserving schema 1 read support.
- [x] Start workers together after they finish configuration and cross-check configured, reported, and traced priorities.
- [x] Run five scenarios three times per policy. The scenarios cover CPU, sleep, mixed work, equal-priority rotation, and finite pressure.
- [x] Collect complete traces and evidence for highest-priority selection, equal-priority rotation, timer preemption, and long waits.
- [x] Run the full upstream xv6 user tests for both policies and an additional functional regression run with tracing enabled for PRIORITY.
- [x] Complete all host tests and independent review and archive results tables, timelines, and the report.

## Scheduling Rules

| Rule | Behavior |
| --- | --- |
| Priority | Integer from 0 to 31, with lower values having higher priority. The default is 16. |
| Setting a priority | A process may change only its own priority. An invalid value returns -1 and preserves the current priority. |
| fork / exec | fork inherits the parent's current priority and exec preserves it. Existing children keep their values after later changes by the parent. |
| PRIORITY selection | Select the RUNNABLE process with the smallest priority value at each scheduling decision. |
| Equal priorities | Rotate through the process table using a circular cursor. |
| Preemption | The existing timer preemption remains in effect. Wakeup, creation, and priority changes take effect at the next scheduling point. |
| RR | The original process table scan ignores priority values. |
| Aging | With no aging, a low-priority process can wait indefinitely while higher-priority work stays runnable. |
| Scope | Formal acceptance covers `CPUS=1`. Strict SMP ordering is outside that scope. |

In a C user program, call `setpriority(int)` to set the priority and return its previous value, `getpriority()` to read it, and `schedpolicy()` to query the policy. `kernel/sched.h` defines the policy codes as RR=0 and PRIORITY=1.

## How to Run

From the repository root, run the commands below.

```sh
# Run five scenarios three times per policy, with API, build-switching, and rule checks, metrics, and plots
python3 phase/phase4/scripts/run.py

# Also run the full usertests for RR and PRIORITY, and the PRIORITY usertests with tracing enabled
python3 phase/phase4/scripts/run.py --upstream-tests

# Run all host tests, including real QEMU and checks for policy mislabeling from inherited environment variables
python3 -m unittest discover -s tests -v
```

Each run builds both policies in temporary copies of the same frozen source, with separate images. Each workload starts a fresh QEMU instance. Use `--config PATH` and `--output-root PATH` to set paths. [Default suite configuration](configs/suite.json)

To run manually, start QEMU with the policy you want to test.

```sh
make CPUS=1 SCHED_POLICY=RR qemu
make CPUS=1 SCHED_POLICY=PRIORITY qemu
```

Then run the following commands in the xv6 shell.

```text
schedtest
tracebench 8192 schedbench cpu 3 100 2000000 0 4,16,28
```

`.sched-policy` records the selected build policy. Changing the parameter rebuilds `proc.o`, and the script verifies RR → PRIORITY → RR in practice. The startup and upstream test drivers pass the strategy explicitly. Phase 1 and 2 entry points force RR even if the inherited environment specifies PRIORITY.

## Matched Workloads and Configuration Barrier

The invocation is `schedbench MODE WORKERS ROUNDS WORK SLEEP_TICKS [p0,p1,...]`. Omitting the vector assigns priority 16 to every worker. A supplied vector must include one value from 0 to 31 per worker. The ready ACK barrier lets the parent send start tokens after all workers set their priorities. The parent prints worker indexes, priorities, and check values together after collecting the results.

**A worker's first RUN usually occurs before it sets its priority.** Response from CREATE to first RUN measures the initial portion of a complete lifecycle, including time before configuration. Interpret the comparison using scheduling decisions, completion times, ready waits, and longest waits. The complete lifecycle still includes configuration and startup overhead.

| Scenario | Configuration |
| --- | --- |
| equal | Three CPU workers at priorities 16/16/16, used to verify equal-priority rotation |
| cpu | Three CPU workers at priorities 4/16/28, each doing the same fixed amount of computation |
| sleep | Three compute-and-sleep workers at priorities 4/16/28 |
| mixed | CPU/sleep/CPU/sleep workers at priorities 4/4/24/24 |
| pressure | Two CPU workers at priorities 0/31 with finite, longer computation, used to show low-priority delay |

RR applies the same priority vector and ignores it for selection. Both policy runs therefore include the same priority-setting calls, barrier, and event overhead. The comparison uses newly configured workloads for both policies and retains the earlier Phase 3 workloads as historical results.

## Data and Scheduling Evidence

Each `runs/<run-id>/` directory contains the files below.

- `metadata.json` and `config.json` record source, tool versions, build commands, status, and configuration.
- `comparison.csv` contains worker metrics and rule-check counts by policy, scenario, and repetition.
- `process_metrics.csv` contains metrics and the actual assigned priority for each complete target.
- `RR/` and `PRIORITY/` contain build and API records, raw output, CSV and metadata, completeness and configuration checks, rule and metrics JSON, and PNG/SVG plots for the first repetition.
- `*-priorities.json` cross-checks independently reported priorities against the trace from CREATE through PRIORITY to EXIT.
- `*-rules.json` checks each observed selection and records equal-priority rotation, RR selections that ignore priorities, timer preemption, and reselection of the same PID.
- Optional regression runs retain the corresponding upstream xv6 user test logs. High-volume traces with tracing enabled can overflow and are explicitly marked unusable for metrics.

The highest-priority check covers the complete observed candidate set within a dedicated, controlled QEMU instance. All background processes on the machine are outside the observation scope. Equal-priority rotation is checked only in the controlled equal scenario, using process table order corresponding to worker creation indexes. Every valid normal experiment must have `dropped=0`.

Before reading results, check for `metadata.status=passed`. Failures retain raw evidence and suppress publication of a successful complete comparison. Curated data is in `results/`, and new runs use their own directories.

## Interpreting the Comparison

Phase 4 uses the Phase 3 units and metric definitions. `time` is raw hardware CSR counts, and `ticks` is uptime ticks. Both retain their original units. Observed runtime includes user time, kernel time, and observation error. The controller has a truncated trace boundary and is excluded from complete lifecycle metrics. Worker shares and Jain's index summarize the observed workers and leave whole-system utilization and fairness during execution outside their scope.

The default long wait threshold is 2,000,000 raw counts. Finite pressure demonstrates delay and long waits for lower-priority workers. Indefinite starvation would require different evidence. Mean ready wait and the number of alerts can fall while waits for the lowest-priority process grow longer. Inspect the longest waits alongside the alerts.

The three repetitions per group support functional validation and an initial comparison. Other host validation ran during collection, so the results support neither significance testing nor general claims of better performance. Phase 5 calls for more repetitions, controlled background load, and reported variation. The Phase 0 single-CPU tracing crash limitation still applies.

Return to the [phase overview](../README.md).
