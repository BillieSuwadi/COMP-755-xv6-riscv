#include "kernel/types.h"
#include "kernel/stat.h"
#include "kernel/trace.h"
#include "kernel/sched.h"
#include "user/user.h"

static char *types[] = {"ATTACH", "CREATE", "READY", "RUN", "PREEMPT", "SLEEP", "WAKE", "EXIT", "PRIORITY"};
static char *states[] = {"UNUSED", "USED", "SLEEPING", "RUNNABLE", "RUNNING", "ZOMBIE"};
static char *reasons[] = {"NONE", "TIMER", "WAKE", "KILL", "USER"};

int
main(int argc, char **argv)
{
  if (argc < 3) {
    fprintf(2, "TRACE_ERROR usage: tracebench capacity command [args...]\n");
    exit(1);
  }
  int capacity = 0;
  for (char *s = argv[1]; *s; s++) {
    if (*s < '0' || *s > '9' || capacity > TRACE_CAPACITY / 10) {
      fprintf(2, "TRACE_ERROR capacity\n");
      exit(1);
    }
    capacity = capacity * 10 + *s - '0';
  }
  if (trace_ctl(TRACE_CLEAR, capacity) < 0 || trace_ctl(TRACE_START, 0) < 0) {
    fprintf(2, "TRACE_ERROR start\n");
    exit(1);
  }
  int pid = fork();
  if (pid == 0) {
    exec(argv[2], &argv[2]);
    fprintf(2, "TRACE_ERROR exec\n");
    exit(1);
  }
  int status = -1;
  if (pid < 0 || wait(&status) != pid)
    status = -1;
  struct trace_info info;
  if (trace_ctl(TRACE_STOP, 0) < 0 || trace_info(&info) < 0) {
    fprintf(2, "TRACE_ERROR stop/info\n");
    exit(1);
  }
  int policy_id = schedpolicy();
  char *policy = policy_id == SCHED_RR ? "RR" :
                 policy_id == SCHED_PRIORITY ? "PRIORITY" : "AGING";
  printf("TRACE_META version=%u capacity=%u count=%u dropped=%lu attempted=%lu session=%lu owner=%d start_time=%lu stop_time=%lu policy=%s\n",
         info.version, info.capacity, info.count, info.dropped, info.attempted,
         info.session, info.owner, info.start_time, info.stop_time, policy);
  printf("TRACE_CSV_BEGIN\n");
  printf("sequence,time,ticks,cpu,pid,ppid,event,old_state,new_state,policy,priority,reason\n");
  struct trace_event batch[TRACE_BATCH];
  for (int offset = 0; offset < info.count;) {
    int n = trace_read(batch, offset, TRACE_BATCH);
    if (n <= 0) {
      fprintf(2, "TRACE_ERROR read\n");
      exit(1);
    }
    for (int i = 0; i < n; i++) {
      struct trace_event *e = &batch[i];
      if (e->type < TRACE_ATTACH || e->type > TRACE_PRIORITY ||
          e->old_state < 0 || e->old_state > 5 || e->new_state < 0 || e->new_state > 5 ||
          e->reason < TRACE_NONE || e->reason > TRACE_USER || e->policy != schedpolicy()) {
        fprintf(2, "TRACE_ERROR corrupt record\n");
        exit(1);
      }
      printf("%lu,%lu,%u,%d,%d,%d,%s,%s,%s,%s,%d,%s\n",
             e->sequence, e->time, e->ticks, e->cpu, e->pid, e->ppid,
             types[e->type], states[e->old_state], states[e->new_state], policy,
             e->priority, reasons[e->reason]);
    }
    offset += n;
  }
  printf("TRACE_CSV_END\n");
  int complete = info.dropped == 0;
  printf("TRACE_END child_status=%d complete=%d\n", status, complete);
  exit(status == 0 && complete ? 0 : 1);
}
