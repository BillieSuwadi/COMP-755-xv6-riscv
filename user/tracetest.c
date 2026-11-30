#include "kernel/types.h"
#include "kernel/stat.h"
#include "kernel/trace.h"
#include "user/user.h"

static void
check(int condition, char *message)
{
  if (!condition) {
    fprintf(2, "TRACETEST_FAIL %s\n", message);
    exit(1);
  }
}

int
main(void)
{
  struct trace_info before, after;
  struct trace_event batch[TRACE_BATCH];
  int fds[2], pid, status;

  // A killed owner must not prevent a new controller from claiming a session.
  check(pipe(fds) == 0, "owner pipe");
  pid = fork();
  check(pid >= 0, "owner fork");
  if (pid == 0) {
    close(fds[0]);
    check(trace_ctl(TRACE_CLEAR, 64) == 0 && trace_ctl(TRACE_START, 0) == 0, "child owns session");
    check(write(fds[1], "x", 1) == 1, "owner ready");
    pause(1000);
    exit(1);
  }
  close(fds[1]);
  char token;
  check(read(fds[0], &token, 1) == 1, "owner started");
  close(fds[0]);
  check(kill(pid) == 0 && wait(&status) == pid, "owner killed");

  check(trace_ctl(TRACE_CLEAR, 0) == -1, "zero capacity");
  check(trace_ctl(TRACE_CLEAR, TRACE_CAPACITY + 1) == -1, "large capacity");
  check(trace_ctl(TRACE_CLEAR, TRACE_CAPACITY) == 0, "claim after owner exit");
  check(trace_ctl(99, 0) == -1, "unknown operation");
  check(trace_info((void *)-1) == -1, "bad info pointer");
  check(trace_ctl(TRACE_START, 0) == 0, "start");
  check(trace_ctl(TRACE_START, 0) == -1, "double start");
  check(trace_ctl(TRACE_CLEAR, 64) == -1, "clear while active");
  check(trace_read(batch, 0, 1) == -1, "read while active");

  pid = fork();
  check(pid >= 0, "access fork");
  if (pid == 0) {
    check(trace_ctl(TRACE_STOP, 0) == -1, "foreign stop");
    check(trace_ctl(TRACE_START, 0) == -1, "foreign start");
    check(trace_ctl(TRACE_CLEAR, 64) == -1, "foreign clear");
    check(trace_info(&after) == -1, "foreign info");
    check(trace_read(batch, 0, 1) == -1, "foreign read");
    pause(2);
    exit(0);
  }
  check(wait(&status) == pid && status == 0, "access child");

  // Block on a pipe with an open writer: timer wakeups cannot cancel this
  // sleep, so kill must produce a WAKE/KILL event.
  check(pipe(fds) == 0, "kill pipe");
  pid = fork();
  check(pid >= 0, "kill fork");
  if (pid == 0) {
    close(fds[1]);
    read(fds[0], &token, 1);
    exit(1);
  }
  close(fds[0]);
  pause(2);
  check(kill(pid) == 0 && wait(&status) == pid && status == -1, "kill sleeping child");
  close(fds[1]);
  check(trace_ctl(TRACE_STOP, 0) == 0 && trace_ctl(TRACE_STOP, 0) == 0, "stop idempotent");
  check(trace_info(&before) == 0 && before.count > 0 && before.dropped == 0, "info count");
  int reader = fork();
  check(reader >= 0, "stopped foreign fork");
  if (reader == 0) {
    check(trace_read(batch, 0, 1) == -1, "foreign stopped read");
    check(trace_info(&after) == -1, "foreign stopped info");
    check(trace_ctl(TRACE_CLEAR, 64) == -1, "foreign stopped clear");
    exit(0);
  }
  check(wait(&status) == reader && status == 0, "stopped foreign child");
  check(trace_read(batch, -1, 1) == -1, "negative offset");
  check(trace_read(batch, before.count + 1, 1) == -1, "large offset");
  check(trace_read(batch, 0, -1) == -1, "negative count");
  check(trace_read(batch, 0, TRACE_BATCH + 1) == -1, "large batch");
  check(trace_read((void *)-1, 0, 1) == -1, "bad read pointer");
  char *page = sbrk(4096);
  check(page != SBRK_ERROR, "copyout test page");
  check(trace_read((void *)(page + 4095), 0, 1) == -1, "cross-boundary read copyout");
  check(trace_info((void *)(page + 4095)) == -1, "cross-boundary info copyout");
  check(sbrk(-4096) != SBRK_ERROR, "free copyout page");
  check(trace_read(batch, 0, 1) == 1 && batch[0].sequence == 0, "retry after bad read");
  check(trace_read(batch, 0, 1) == 1 && batch[0].sequence == 0, "nonconsuming read");
  check(trace_read(batch, before.count, 1) == 0, "end of buffer");
  check(trace_read((void *)-1, 0, 0) == 0, "zero batch");
  int kill_wake = 0;
  for (int offset = 0; offset < before.count;) {
    int n = trace_read(batch, offset, TRACE_BATCH);
    check(n > 0, "scan kill wake");
    for (int i = 0; i < n; i++)
      if (batch[i].pid == pid && batch[i].type == TRACE_WAKE && batch[i].reason == TRACE_KILL)
        kill_wake = 1;
    offset += n;
  }
  check(kill_wake, "kill wake reason recorded");
  pause(1);
  check(trace_info(&after) == 0 && after.count == before.count, "stopped buffer stable");
  check(trace_ctl(TRACE_START, 0) == -1, "restart requires clear");

  check(trace_ctl(TRACE_CLEAR, 4) == 0 && trace_info(&after) == 0, "clear next session");
  check(after.session > before.session && after.count == 0 && after.attempted == 0, "session reset");
  check(trace_ctl(TRACE_START, 0) == 0, "overflow start");
  pause(6);
  check(trace_ctl(TRACE_STOP, 0) == 0 && trace_info(&after) == 0, "overflow stop");
  check(after.count == 4 && after.dropped > 0 && after.attempted == after.count + after.dropped,
        "overflow accounting");
  check(trace_read(batch, 0, TRACE_BATCH) == 4, "overflow prefix");
  for (int i = 0; i < 4; i++)
    check(batch[i].sequence == i, "prefix order");
  printf("TRACETEST_OK ownership invalid_args copyout reset owner_exit kill_wake overflow\n");
  exit(0);
}
