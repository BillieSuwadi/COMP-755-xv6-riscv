# Phase 4: Static Priority Scheduling Design

Specify the rules first, then verify the implementation and compare the policies under matched workloads. The values below were chosen for this phase. The scheduler uses static priorities without aging, MLFQ, lottery scheduling, or an LLM.

## Rules

- Build with `SCHED_POLICY=RR|PRIORITY`. RR is the default. Changing the build parameter rebuilds the scheduler object and is sufficient to switch policies.
- Priorities range from 0 to 31. Lower numbers have higher priority, and the default is 16. A successful fork inherits the parent's current priority, and exec preserves it. Existing children keep their values after later changes by the parent.
- `setpriority(int)` changes the calling process's priority and returns the previous value. An invalid input returns -1 and preserves the current value. `getpriority()` reads the current value. `schedpolicy()` returns the build policy.
- RR retains the original process table scan and ignores priority ordering. At each scheduling decision, PRIORITY scans all RUNNABLE processes and selects the one with the smallest priority value.
- Among equal priorities, rotate through the process table with a circular cursor. Advance the cursor after each successful selection.
- Preserve timer preemption. A higher-priority wakeup, process creation, or a priority change by the running process takes effect at the next scheduling point caused by the timer, blocking, or exit.
- Without aging, a low-priority process may wait indefinitely if higher-priority processes are always RUNNABLE. Use finite high-priority workloads to demonstrate delay and long waits in experiments that terminate. Finite waits leave indefinite starvation unverified.
- Formal experiments use `CPUS=1`. Strict priority order across CPUs is outside the guarantee and acceptance scope. The scan holds one `p.lock` at a time, and `swtch` uses the existing locking discipline.

## Tracing and Compatibility

New builds export trace schema 2 with the existing field layout. `policy` is RR or PRIORITY, and `priority` is the actual value from 0 to 31. The new PRIORITY event records RUNNING → RUNNING with `reason=USER` when the priority changes. CREATE records the inherited value, and subsequent ordinary events must agree with the most recently recorded priority.

Schema 1 still permits only RR with `priority=0`. Historical CSVs retain their original values. Both new policies share the schema, buffer, and tracing path. The host validator supports v1 and v2, the Phase 3 entry point remains limited to RR, and the common metrics engine works for both policies. A PRIORITY event only splits a RUNNING interval, contributing zero switch edges and zero ready wait.

## Workloads and Experiments

Extend `schedbench` to accept an optional priority vector and report each worker's index and priority. Add a ready ACK pipe so the parent sends start tokens after all workers set their priorities. Use the same workload version and configuration for both policies. Complete lifecycles still include post-fork configuration and startup overhead. The first RUN usually precedes the priority change, so the CREATE-to-first-RUN response includes time before configuration. Verify decisions and ready waits against the complete event state and actual priorities.

Run CPU, sleep, and mixed workloads, plus equal-priority CPU rotation and finite high-priority pressure, three times per policy. Test the API range, changes to the caller, the default, inheritance, exec, and isolation of parent and child priorities. Use traces to check observed candidate priorities at each PRIORITY RUN, equal-priority rotation, and timer PREEMPT. Compare response, waiting, turnaround, runtime, dispatches, shares, and Jain's index while keeping thresholds, units, and population definitions explicit.

Build both policies from the same source snapshot and start a new QEMU instance for each workload. Record the parameters, build policy, source and runner hashes, and all events. Normal experiments require zero overflow. Run the full upstream xv6 `usertests` once for each policy with tracing disabled. Run an additional functional regression for PRIORITY with tracing enabled and mark overflowing traces unusable for metrics. The Phase 0 single-CPU tracing crash limitation still applies.

## Acceptance

The rule and API tests pass. Trace v1 data remains readable, and v2 priority changes can be verified. Every normal trace is complete, and highest-priority selection checks show zero violations. Collect evidence for equal-priority rotation and preemption. The RR and PRIORITY comparison tables and plots are reproducible for all three matched workloads. The upstream tests have no new unexplained failures. Formal statistics with additional repetitions are deferred to Phase 5.
