#include "kernel/types.h"
#include "kernel/stat.h"
#include "kernel/sched.h"
#include "user/user.h"

static void
check(int condition, char *message)
{
  if (!condition) {
    fprintf(2, "SCHEDTEST_FAIL %s\n", message);
    exit(1);
  }
}

int
main(int argc, char **argv)
{
  if (argc == 2 && strcmp(argv[1], "inherit") == 0) {
    check(getpriority() == 7, "exec preserves inherited priority");
    exit(0);
  }
  check(getpriority() == PRIORITY_DEFAULT, "default 16");
  int policy = schedpolicy();
  check(policy == SCHED_RR || policy == SCHED_PRIORITY || policy == SCHED_AGING,
        "known policy");
  check(setpriority(-1) == -1 && getpriority() == 16, "reject negative");
  check(setpriority(32) == -1 && getpriority() == 16, "reject high");
  check(setpriority(0) == 16 && getpriority() == 0, "minimum");
  check(setpriority(31) == 0 && getpriority() == 31, "maximum");
  check(setpriority(7) == 31, "prepare inheritance");
  int pid = fork();
  check(pid >= 0, "fork");
  if (pid == 0) {
    check(getpriority() == 7, "fork inheritance");
    char *args[] = {"schedtest", "inherit", 0};
    exec("schedtest", args);
    exit(1);
  }
  check(setpriority(15) == 7, "parent changes independently");
  int status;
  check(wait(&status) == pid && status == 0, "child retained 7 through exec");
  check(getpriority() == 15, "child cannot change parent");
  check(setpriority(16) == 15, "restore default");
  printf("SCHEDTEST_OK policy=%s range default self fork exec isolation\n",
         policy == SCHED_RR ? "RR" : policy == SCHED_PRIORITY ? "PRIORITY" : "AGING");
  exit(0);
}
