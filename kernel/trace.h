#ifndef XV6_TRACE_H
#define XV6_TRACE_H

#define TRACE_VERSION 2
#define TRACE_CAPACITY 8192
#define TRACE_BATCH 8
#define TRACE_CLEAR 0
#define TRACE_START 1
#define TRACE_STOP 2
#define TRACE_RR 0
#define TRACE_PRIORITY_POLICY 1

enum trace_type {
  TRACE_ATTACH, TRACE_CREATE, TRACE_READY, TRACE_RUN,
  TRACE_PREEMPT, TRACE_SLEEP, TRACE_WAKE, TRACE_EXIT, TRACE_PRIORITY
};
enum trace_reason { TRACE_NONE, TRACE_TIMER, TRACE_NORMAL_WAKE, TRACE_KILL, TRACE_USER };

struct trace_event {
  uint64 sequence;
  uint64 time;
  uint ticks;
  int cpu;
  int pid;
  int ppid;
  int type;
  int old_state;
  int new_state;
  int policy;
  int priority;
  int reason;
};

struct trace_info {
  uint version;
  uint capacity;
  uint count;
  uint enabled;
  uint64 dropped;
  uint64 attempted;
  uint64 session;
  uint64 start_time;
  uint64 stop_time;
  int owner;
  uint started;
};
#endif
