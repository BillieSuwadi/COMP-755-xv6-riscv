// Phase 1: fixed-work CPU/sleep workloads, without scheduler instrumentation.
#include "kernel/types.h"
#include "kernel/stat.h"
#include "user/user.h"
#include "kernel/sched.h"

#define MAXWORKERS 8

struct result {
  int pid;
  int sleeper;
  uint elapsed;
  uint checksum;
  int index;
  int priority;
};

static int
number(char *s, int max)
{
  int n = 0;
  if (*s == 0)
    return -1;
  for (; *s; s++) {
    if (*s < '0' || *s > '9' || n > (max - (*s - '0')) / 10)
      return -1;
    n = n * 10 + *s - '0';
    if (n > max)
      return -1;
  }
  return n;
}

static int
readall(int fd, void *buf, int size)
{
  int done = 0, n;
  while (done < size) {
    n = read(fd, (char *)buf + done, size - done);
    if (n <= 0)
      return -1;
    done += n;
  }
  return 0;
}

int
main(int argc, char **argv)
{
  int workers, rounds, work, ticks, mode;
  if (argc != 6 && argc != 7)
    goto usage;
  mode = strcmp(argv[1], "cpu") == 0 ? 0 :
         strcmp(argv[1], "sleep") == 0 ? 1 :
         strcmp(argv[1], "mixed") == 0 ? 2 : -1;
  workers = number(argv[2], MAXWORKERS);
  rounds = number(argv[3], 1000);
  work = number(argv[4], 10000000);
  ticks = number(argv[5], 100);
  if (mode < 0 || workers < 1 || rounds < 1 || work < 1 || ticks < 0 ||
      (mode == 0 && ticks != 0) || (mode != 0 && ticks == 0) ||
      (mode == 2 && workers < 2))
    goto usage;

  int priorities[MAXWORKERS];
  for (int i = 0; i < workers; i++)
    priorities[i] = PRIORITY_DEFAULT;
  if (argc == 7) {
    char *s = argv[6];
    for (int i = 0; i < workers; i++) {
      if (*s < '0' || *s > '9')
        goto usage;
      int n = 0;
      while (*s >= '0' && *s <= '9') {
        n = n * 10 + *s++ - '0';
        if (n > PRIORITY_MAX)
          goto usage;
      }
      priorities[i] = n;
      if (i < workers - 1) {
        if (*s++ != ',')
          goto usage;
      } else if (*s != 0) {
        goto usage;
      }
    }
  }
  int gate[2], results[2], ready[2];
  if (pipe(gate) < 0) {
    fprintf(2, "BENCH_ERROR pipe\n");
    exit(1);
  }
  if (pipe(results) < 0) {
    close(gate[0]);
    close(gate[1]);
    fprintf(2, "BENCH_ERROR pipe\n");
    exit(1);
  }
  if (pipe(ready) < 0) {
    close(gate[0]); close(gate[1]); close(results[0]); close(results[1]);
    fprintf(2, "BENCH_ERROR ready pipe\n");
    exit(1);
  }
  printf("BENCH_BEGIN mode=%s workers=%d rounds=%d work=%d sleep_ticks=%d\n",
         argv[1], workers, rounds, work, ticks);
  int created = 0, failed = 0;
  for (int i = 0; i < workers; i++) {
    int pid = fork();
    if (pid < 0) {
      failed = 1;
      break;
    }
    if (pid == 0) {
      close(gate[1]);
      close(results[0]);
      close(ready[0]);
      char token;
      if (setpriority(priorities[i]) < 0 || write(ready[1], "r", 1) != 1)
        exit(1);
      close(ready[1]);
      if (read(gate[0], &token, 1) != 1)
        exit(1);
      close(gate[0]);
      struct result r;
      r.pid = getpid();
      r.index = i;
      r.priority = getpriority();
      r.sleeper = mode == 1 || (mode == 2 && i % 2 == 1);
      uint start = uptime();
      // Volatile unsigned arithmetic keeps the fixed computation observable.
      volatile uint state = 1;
      for (int round = 0; round < rounds; round++) {
        for (int j = 0; j < work; j++)
          state = state * 1664525U + 1013904223U;
        if (r.sleeper && pause(ticks) < 0)
          exit(1);
      }
      r.elapsed = (uint)uptime() - start;
      r.checksum = state;
      if (write(results[1], &r, sizeof(r)) != sizeof(r))
        exit(1);
      close(results[1]);
      exit(0);
    }
    created++;
  }
  close(gate[0]);
  close(results[1]);
  close(ready[1]);
  char tokens[MAXWORKERS];
  if (!failed && readall(ready[0], tokens, created) < 0)
    failed = 1;
  close(ready[0]);
  uint start = uptime();
  memset(tokens, 'x', sizeof(tokens));
  if (!failed && write(gate[1], tokens, created) != created)
    failed = 1;
  close(gate[1]);

  // At most 8 * 24 bytes, below pipe capacity; children do not print.
  struct result rows[MAXWORKERS];
  int received = 0;
  if (!failed) {
    for (; received < created; received++) {
      if (readall(results[0], &rows[received], sizeof(rows[0])) < 0) {
        failed = 1;
        break;
      }
    }
  }
  close(results[0]);
  for (int i = 0; i < created; i++) {
    int status;
    if (wait(&status) < 0 || status != 0)
      failed = 1;
  }
  uint elapsed = (uint)uptime() - start;
  if (failed || received != workers) {
    fprintf(2, "BENCH_ERROR worker failure\n");
    exit(1);
  }
  for (int i = 0; i < received; i++)
    printf("WORKER pid=%d role=%s elapsed_ticks=%u checksum=%u index=%d priority=%d\n",
           rows[i].pid, rows[i].sleeper ? "sleep" : "cpu",
           rows[i].elapsed, rows[i].checksum, rows[i].index, rows[i].priority);
  printf("BENCH_OK mode=%s workers=%d elapsed_ticks=%u\n", argv[1], workers, elapsed);
  exit(0);

usage:
  fprintf(2, "BENCH_ERROR usage: schedbench cpu|sleep|mixed workers rounds work sleep_ticks [p0,p1,...]\n");
  exit(1);
}
