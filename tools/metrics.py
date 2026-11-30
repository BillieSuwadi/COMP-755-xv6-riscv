"""Scheduling metrics from complete, single-CPU trace-v1 state intervals."""
from collections import Counter
from statistics import fmean

from trace_format import validate_trace

STATE_FIELDS = {"USED": "setup", "RUNNABLE": "waiting", "RUNNING": "runtime", "SLEEPING": "sleeping"}


def analyze_trace(meta, rows, end, *, worker_pids, ready_wait_threshold=2000000):
    validation = validate_trace(meta, rows, end)
    if type(ready_wait_threshold) is not int or ready_wait_threshold <= 0:
        raise ValueError("ready_wait_threshold must be a positive hardware-time count")
    workers = set(worker_pids)
    if (not workers or len(workers) != len(worker_pids) or
            any(type(pid) is not int or pid <= 0 for pid in worker_pids) or
            not workers <= set(validation["completed_pids"])):
        raise ValueError("Worker cohort must contain distinct, fully observed target PIDs")
    states, intervals = {}, []
    for event in rows:
        pid, kind = event["pid"], event["event"]
        if pid == meta["owner"]:
            continue  # ATTACH is an explicit partial-lifecycle boundary.
        if kind == "CREATE":
            states[pid] = dict(last=event, first_run=None, sums=Counter(), counts=Counter(),
                               max_wait_time=0, max_wait_ticks=0, arrival=event)
            continue
        p = states[pid]
        previous = p["last"]
        state = previous["new_state"]
        field = STATE_FIELDS[state]
        interval = dict(pid=pid, role="worker" if pid in workers else "command", state=state,
                        sequence_start=previous["sequence"], sequence_end=event["sequence"])
        for unit in ("time", "ticks"):
            duration = event[unit] - previous[unit]
            if duration < 0:
                raise ValueError("Negative state interval")
            p["sums"][field + "_" + unit] += duration
            interval.update({"start_" + unit: previous[unit], "end_" + unit: event[unit],
                             "duration_" + unit: duration})
            if state == "RUNNABLE":
                key = "max_wait_" + unit
                p[key] = max(p[key], duration)
        intervals.append(interval)
        if kind == "RUN":
            p["counts"]["dispatch"] += 1
            p["counts"]["ready_interval"] += 1
            if p["first_run"] is None:
                p["first_run"] = event
        if kind in ("PREEMPT", "SLEEP", "EXIT"):
            p["counts"]["deschedule"] += 1
        if kind == "PREEMPT":
            p["counts"]["preempt"] += 1
        p["last"] = event

    processes = []
    for pid, p in sorted(states.items()):
        arrival, finish, first = p["arrival"], p["last"], p["first_run"]
        result = dict(pid=pid, ppid=arrival["ppid"], role="worker" if pid in workers else "command")
        for unit in ("time", "ticks"):
            for name, event in (("arrival", arrival), ("first_run", first), ("completion", finish)):
                result[name + "_" + unit] = event[unit]
            result["turnaround_" + unit] = finish[unit] - arrival[unit]
            result["response_" + unit] = first[unit] - arrival[unit]
            for field in STATE_FIELDS.values():
                result[field + "_" + unit] = p["sums"][field + "_" + unit]
            if result["turnaround_" + unit] != sum(result[f + "_" + unit] for f in STATE_FIELDS.values()):
                raise ValueError(f"PID {pid}: lifecycle partition does not sum to turnaround")
            result["max_ready_wait_" + unit] = p["max_wait_" + unit]
        for name in ("dispatch", "deschedule", "preempt", "ready_interval"):
            result[name + "_count"] = p["counts"][name]
        if result["dispatch_count"] != result["deschedule_count"]:
            raise ValueError("Unbalanced scheduler context-switch edges")
        result["scheduler_context_switch_edges"] = result["dispatch_count"] + result["deschedule_count"]
        result["long_ready_wait"] = result["max_ready_wait_time"] >= ready_wait_threshold
        processes.append(result)

    cohort = [p for p in processes if p["pid"] in workers]
    summary = dict(worker_count=len(cohort), target_count=len(processes), controller_excluded=meta["owner"],
                   ready_wait_threshold_time=ready_wait_threshold,
                   long_wait_pids=[p["pid"] for p in cohort if p["long_ready_wait"]],
                   worker_dispatches=sum(p["dispatch_count"] for p in cohort),
                   worker_context_switch_edges=sum(p["scheduler_context_switch_edges"] for p in cohort))
    for unit in ("time", "ticks"):
        runtimes = [p["runtime_" + unit] for p in cohort]
        total = sum(runtimes)
        squares = sum(n * n for n in runtimes)
        window = max(p["completion_" + unit] for p in cohort) - min(p["arrival_" + unit] for p in cohort)
        target_total = sum(p["runtime_" + unit] for p in processes)
        summary["worker_runtime_" + unit] = total
        summary["worker_window_" + unit] = window
        summary["worker_jain_" + unit] = total * total / (len(cohort) * squares) if squares else None
        summary["worker_throughput_per_" + unit + "_unit"] = len(cohort) / window if window else None
        for field in ("response", "waiting", "runtime", "turnaround", "sleeping", "setup"):
            summary["mean_worker_" + field + "_" + unit] = fmean(p[field + "_" + unit] for p in cohort)
        for p in processes:
            suffix = "" if unit == "time" else "_ticks"
            p["worker_share_pct" + suffix] = (100 * p["runtime_" + unit] / total
                                               if p["pid"] in workers and total else None)
            p["target_share_pct" + suffix] = 100 * p["runtime_" + unit] / target_total if target_total else None
    throughput = summary["worker_throughput_per_time_unit"]
    summary["workers_per_million_time_units"] = throughput * 1000000 if throughput is not None else None
    return dict(processes=processes, summary=summary, intervals=intervals, validation=validation)
