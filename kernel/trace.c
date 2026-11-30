#include "types.h"
#include "param.h"
#include "riscv.h"
#include "spinlock.h"
#include "proc.h"
#include "trace.h"
#include "defs.h"

static struct spinlock trace_lock;
static struct trace_event events[TRACE_CAPACITY];
static struct trace_info info;
extern uint ticks;

void
traceinit(void)
{
  initlock(&trace_lock, "trace");
  info.version = TRACE_VERSION;
  info.capacity = TRACE_CAPACITY;
}

// trace_lock held; no allocation, copyout, other locks or printing here.
static void
append(struct proc *p, int type, int old, int next, int reason)
{
  uint64 sequence = info.attempted++;
  if (info.count == info.capacity) {
    info.dropped++;
    return;
  }
  struct trace_event *e = &events[info.count++];
  e->sequence = sequence;
  e->time = r_time();
  e->ticks = __atomic_load_n(&ticks, __ATOMIC_RELAXED);
  e->cpu = cpuid();
  e->pid = p->pid;
  e->ppid = p->trace_parent_pid;
  e->type = type;
  e->old_state = old;
  e->new_state = next;
  e->policy = scheduler_policy();
  e->priority = p->priority;
  e->reason = reason;
}

// Caller holds p->lock. Lock order is always p->lock -> trace_lock.
void
trace_record(struct proc *p, int type, int old, int next, int reason)
{
  if (!__atomic_load_n(&info.enabled, __ATOMIC_RELAXED))
    return;
  acquire(&trace_lock);
  if (info.enabled && p->trace_session == info.session)
    append(p, type, old, next, reason);
  release(&trace_lock);
}

// Called early in kexit; descendants retain an obsolete session number.
void
trace_owner_exit(struct proc *p)
{
  acquire(&trace_lock);
  if (info.owner == p->pid) {
    __atomic_store_n(&info.enabled, 0, __ATOMIC_RELAXED);
    info.stop_time = r_time();
    info.owner = 0;
  }
  release(&trace_lock);
}

uint64
sys_trace_ctl(void)
{
  int operation, capacity, result = -1;
  argint(0, &operation);
  argint(1, &capacity);
  struct proc *p = myproc();
  acquire(&p->lock);
  acquire(&trace_lock);
  if (operation == TRACE_CLEAR) {
    if (capacity >= 1 && capacity <= TRACE_CAPACITY && !info.enabled &&
        (info.owner == 0 || info.owner == p->pid)) {
      info.capacity = capacity;
      info.count = 0;
      info.dropped = 0;
      info.attempted = 0;
      info.session++;
      info.owner = p->pid;
      info.started = 0;
      info.start_time = info.stop_time = 0;
      p->trace_session = 0;
      result = 0;
    }
  } else if (info.owner == p->pid) {
    if (operation == TRACE_START && !info.enabled && !info.started) {
      info.started = 1;
      info.start_time = r_time();
      p->trace_session = info.session;
      __atomic_store_n(&info.enabled, 1, __ATOMIC_RELAXED);
      append(p, TRACE_ATTACH, RUNNING, RUNNING, TRACE_NONE);
      result = 0;
    } else if (operation == TRACE_STOP) {
      if (info.enabled) {
        __atomic_store_n(&info.enabled, 0, __ATOMIC_RELAXED);
        info.stop_time = r_time();
      }
      result = 0;
    }
  }
  release(&trace_lock);
  release(&p->lock);
  return result;
}

uint64
sys_trace_info(void)
{
  uint64 addr;
  argaddr(0, &addr);
  struct proc *p = myproc();
  struct trace_info snapshot;
  acquire(&trace_lock);
  if (info.owner != p->pid) {
    release(&trace_lock);
    return -1;
  }
  snapshot = info;
  release(&trace_lock);
  return copyout(p->pagetable, p->sz, addr, (char *)&snapshot, sizeof(snapshot));
}

uint64
sys_trace_read(void)
{
  uint64 addr;
  int offset, count;
  argaddr(0, &addr);
  argint(1, &offset);
  argint(2, &count);
  struct proc *p = myproc();
  struct trace_event batch[TRACE_BATCH];
  acquire(&trace_lock);
  if (info.owner != p->pid || info.enabled || offset < 0 ||
      offset > info.count || count < 0 || count > TRACE_BATCH) {
    release(&trace_lock);
    return -1;
  }
  if (count > info.count - offset)
    count = info.count - offset;
  memmove(batch, &events[offset], count * sizeof(batch[0]));
  release(&trace_lock);
  // copyout can fault/allocate: never hold the trace spinlock here.
  if (count && copyout(p->pagetable, p->sz, addr, (char *)batch,
                       count * sizeof(batch[0])) < 0)
    return -1;
  return count;
}
