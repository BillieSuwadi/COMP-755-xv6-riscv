# Phase 2: Scheduling Trace Design

Phase 2 preserves the upstream round-robin (RR) selection rule and focuses on single-CPU operation. It records, exports, and checks traces. A scheduling metrics engine and new policies are outside this phase.

## Design and Scope

The design uses a locked, bounded in-memory buffer that covers only the experiment process subtree. This keeps shell and unrelated activity out of the trace and avoids interpreting partial histories for processes that already existed at startup. Keeping the earliest events and counting later losses makes incomplete experiments identifiable. The kernel hot path avoids printing, allocation, and file access.

The controller attaches to the current session after CLEAR and START. The session includes the controller and descendants from subsequent successful forks. ATTACH (RUNNING → RUNNING) marks the existing controller's entry into the trace. New target processes have complete traces from creation to exit. Existing child processes remain outside the session. Stopping a session preserves all process scheduling states.

## Events

Version 1 uses the fields `sequence`, `time`, `ticks`, `cpu`, `pid`, `ppid`, `event`, `old_state`, `new_state`, `policy`, `priority`, and `reason`.

- `time` holds raw RISC-V time CSR units, distinct from uptime ticks. This phase leaves the values in raw units.
- `ticks` is an atomic sample of the global uptime tick count. Reading it without `tickslock` avoids deadlock from acquiring locks out of order with respect to `tickslock → p.lock → trace.lock`. The timer still updates ticks under its existing `tickslock`, using an atomic addition.
- `sequence` starts at 0 and increments on each attempted write. Stored events form a contiguous prefix within a session.
- `cpu` identifies the CPU that recorded the event. For WAKE and CREATE, this can be where the waking or creating process executes, while the target is not yet running.
- `ppid` stores the parent PID at successful fork in the process structure, avoiding unlocked access to the parent pointer in the hot path.
- `policy=RR` and `priority=0` are reserved fields. Phase 2 adds no priority behavior.

ATTACH records RUNNING → RUNNING. CREATE records UNUSED → USED at the logical creation point for a successful fork. READY records USED → RUNNABLE, and RUN records RUNNABLE → RUNNING. PREEMPT records RUNNING → RUNNABLE when the timer calls `yield`, its only caller here. SLEEP records RUNNING → SLEEPING only when `sleep()` actually changes the state. WAKE records SLEEPING → RUNNABLE for both ordinary and kill-triggered wakeups, distinguished by `reason`. EXIT records RUNNING → ZOMBIE. READY occurs once, and the trace represents only actual state changes apart from ATTACH.

## Buffer and Interfaces

The maximum buffer size is 8192 events. CLEAR accepts a logical capacity of 1–8192. Once full, the buffer preserves old events and increments `dropped` and `attempted` as it discards new events. Normal data requires `dropped=0` and `attempted=count`. The deliberate overflow test must report an incomplete trace and keep it out of normal results.

`kernel/trace.h` defines the interfaces and their shared, fixed-layout structures.

- `int trace_ctl(int operation, int capacity)` accepts CLEAR=0, START=1, and STOP=2. CLEAR is only allowed while stopped. START requires a preceding CLEAR and can be called once per clear operation. STOP is idempotent for the owner.
- `int trace_info(struct trace_info *)` lets the owner read the version, capacity, stored count, dropped count, attempted count, session, owner, enabled flag, and starting and ending hardware counter values.
- `int trace_read(struct trace_event *, int offset, int count)` lets the owner read up to 8 records per batch after stopping. It returns the number read and preserves records for subsequent reads. Valid offsets range from 0 through the number of stored events, and valid counts range from 0 through 8. Invalid addresses or parameters return -1.

The three system call numbers immediately follow upstream syscall number 22. The owner's PID determines who can control and read the session. When the owner exits, tracing stops and ownership is released. The next owner can clear and create a new session with a fresh identity. This interface is for teaching use and has no cross-user permission model.

The lock order is `p.lock → trace.lock`. The trace lock is released before acquiring any other lock or calling `copyout`. A read first copies a small fixed batch to the kernel stack, then releases the trace lock and calls `copyout`. Failed reads leave all records available. Ownership prevents concurrent user threads from changing the reader's session. The new lock is released before `sched` and `swtch`. The disabled path checks `enabled` quickly, and writers recheck the session under the lock before recording.

## Export and Acceptance

`tracebench CAPACITY COMMAND [ARGS...]` starts a session, uses fork and exec to launch the command, waits, stops the session, and exports CSV and metadata in batches. It reports failure if records were lost or the child failed, while preserving the available data. The controller's own trace is partial at the observation boundaries. Every newly created descendant must have a complete trace from creation to exit.

`tracecase` exercises fork → pause → exit → wait in an example small enough to check manually. `tracetest` covers interface errors, the session lifecycle, cross-process access, cleanup after owner death, and overflow.

The host checks the format, sequence numbers, monotonic timestamps, state continuity, complete child lifecycles, and overflow. Phase 3 handles scheduling metrics. Run the small example and the three existing workloads with three repetitions per workload. Run deliberate overflow separately. Check the full upstream user tests with tracing disabled by default and with tracing continuously enabled. Artifacts go under `phase/phase2/`, with independent source and metadata records for each run.
