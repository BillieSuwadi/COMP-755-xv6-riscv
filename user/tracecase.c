// Tiny hand-checkable lifecycle: fork, timer sleep, exit, parent's wait.
#include "kernel/types.h"
#include "kernel/stat.h"
#include "user/user.h"

int
main(void)
{
  int pid = fork();
  if (pid < 0)
    exit(1);
  if (pid == 0) {
    if (pause(2) < 0)
      exit(1);
    exit(0);
  }
  int status;
  if (wait(&status) != pid || status != 0)
    exit(1);
  printf("TRACECASE parent=%d child=%d OK\n", getpid(), pid);
  exit(0);
}
