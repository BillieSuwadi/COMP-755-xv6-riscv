"""Phase 2 export integrity checks only; scheduling metrics belong to Phase 3."""
from collections import Counter
import csv
import io
import re

FIELDS = ["sequence", "time", "ticks", "cpu", "pid", "ppid", "event",
          "old_state", "new_state", "policy", "priority", "reason"]
TRANSITIONS = {"ATTACH": ("RUNNING", "RUNNING"), "CREATE": ("UNUSED", "USED"),
               "READY": ("USED", "RUNNABLE"), "RUN": ("RUNNABLE", "RUNNING"),
               "PREEMPT": ("RUNNING", "RUNNABLE"), "SLEEP": ("RUNNING", "SLEEPING"),
               "WAKE": ("SLEEPING", "RUNNABLE"), "EXIT": ("RUNNING", "ZOMBIE"),
               "PRIORITY": ("RUNNING", "RUNNING")}


def parse_export(text):
    text = text.replace("\r", "")
    def keyvalues(prefix):
        matches = re.findall(r"^" + prefix + r" (.+)$", text, re.MULTILINE)
        if len(matches) != 1:
            raise ValueError(f"Expected one {prefix}")
        values = {}
        for item in matches[0].split():
            key, value = item.split("=", 1)
            if key in values:
                raise ValueError(f"Duplicate {prefix} field")
            values[key] = value if key == "policy" else int(value)
        return values
    meta, end = keyvalues("TRACE_META"), keyvalues("TRACE_END")
    csv_sections = re.findall(r"^TRACE_CSV_BEGIN\n(.*?)^TRACE_CSV_END$", text,
                              re.MULTILINE | re.DOTALL)
    if len(csv_sections) != 1 or "TRACE_ERROR" in text:
        raise ValueError("Missing/invalid trace CSV export")
    return meta, parse_csv(csv_sections[0]), end


def parse_csv(text):
    """Parse an entire standalone CSV; no console delimiters or ignored tail."""
    try:
        reader = csv.DictReader(io.StringIO(text), strict=True)
        if reader.fieldnames != FIELDS:
            raise ValueError("Unknown CSV schema")
        rows = []
        for raw in reader:
            if None in raw or any(v is None for v in raw.values()):
                raise ValueError("Wrong CSV column count")
            rows.append({k: int(v) if k in ("sequence", "time", "ticks", "cpu", "pid", "ppid", "priority")
                         else v for k, v in raw.items()})
        return rows
    except csv.Error as error:
        raise ValueError(f"Malformed CSV: {error}") from error


def validate_trace(meta, rows, end, allow_incomplete=False):
    required = {"version", "capacity", "count", "dropped", "attempted", "session",
                "owner", "start_time", "stop_time", "policy"}
    if set(meta) != required or set(end) != {"child_status", "complete"}:
        raise ValueError("Unknown/missing metadata fields")
    if (meta["version"] not in (1,2) or meta["policy"] not in ("RR","PRIORITY","AGING") or
            (meta["version"] == 1 and meta["policy"] != "RR") or
            not 1 <= meta["capacity"] <= 8192 or not 1 <= meta["count"] <= meta["capacity"] or
            meta["count"] != len(rows) or meta["dropped"] < 0 or
            meta["attempted"] != meta["count"] + meta["dropped"] or
            meta["owner"] <= 0 or meta["session"] <= 0 or
            not 0 < meta["start_time"] <= meta["stop_time"] or end["child_status"] != 0):
        raise ValueError("Invalid trace metadata or failed child")
    complete = meta["dropped"] == 0
    if end["complete"] != int(complete) or (not complete and not allow_incomplete):
        raise ValueError("Incomplete trace: dropped events")
    if not complete and meta["count"] != meta["capacity"]:
        raise ValueError("Dropped count without full prefix")
    states, parents, priorities = {}, {}, {}
    running = None
    last_time, last_tick = meta["start_time"], 0
    counts = Counter()
    for seq, event in enumerate(rows):
        pid, kind = event["pid"], event["event"]
        old, new = event["old_state"], event["new_state"]
        if (event["sequence"] != seq or event["cpu"] != 0 or pid <= 0 or event["ppid"] < 0 or
                not last_time <= event["time"] <= meta["stop_time"] or event["ticks"] < last_tick or
                event["policy"] != meta["policy"] or
                (event["priority"] != 0 if meta["version"] == 1 else not 0 <= event["priority"] <= 31) or
                (meta["version"] == 1 and kind == "PRIORITY") or
                TRANSITIONS.get(kind) != (old, new)):
            raise ValueError(f"Invalid event/order at sequence {seq}")
        expected_reasons = (("TIMER",) if kind == "PREEMPT" else ("WAKE", "KILL") if kind == "WAKE"
                            else ("USER",) if kind == "PRIORITY" else ("NONE",))
        if event["reason"] not in expected_reasons:
            raise ValueError(f"Invalid reason at sequence {seq}")
        if kind == "ATTACH":
            if seq != 0 or pid != meta["owner"]:
                raise ValueError("ATTACH must initialize owner at sequence zero")
            running = pid
        elif kind == "CREATE":
            if pid in states or states.get(event["ppid"]) != "RUNNING":
                raise ValueError("Invalid creation or unobserved/nonrunning parent")
            if event["priority"] != priorities[event["ppid"]]:
                raise ValueError("Child priority does not inherit birth parent")
        elif states.get(pid) != old:
            raise ValueError(f"Broken state chain for PID {pid} at {seq}")
        if seq == 0 and kind != "ATTACH":
            raise ValueError("Missing owner attachment")
        if pid in parents and parents[pid] != event["ppid"]:
            raise ValueError("Birth parent changed")
        if pid in priorities and kind != "PRIORITY" and event["priority"] != priorities[pid]:
            raise ValueError("Unrecorded priority change")
        if kind == 'PRIORITY' and priorities[pid] == event['priority']:
            raise ValueError('PRIORITY must record an actual value change')
        if kind == "RUN":
            if running is not None:
                raise ValueError("Two running processes on one CPU")
            running = pid
        if kind in ("PREEMPT", "SLEEP", "EXIT"):
            if running != pid:
                raise ValueError("Nonrunning process released CPU")
            running = None
        states[pid], parents[pid] = new, event["ppid"]
        priorities[pid] = event["priority"]
        last_time, last_tick = event["time"], event["ticks"]
        counts[kind] += 1
    targets = {pid: state for pid, state in states.items() if pid != meta["owner"]}
    if complete and (not targets or any(s != "ZOMBIE" for s in targets.values()) or
                     states.get(meta["owner"]) != "RUNNING"):
        raise ValueError("Incomplete target lifecycle or controller boundary")
    return dict(complete=complete, event_count=len(rows), event_counts=dict(counts),
                completed_pids=sorted(pid for pid, state in targets.items() if state == "ZOMBIE"),
                final_states=states, owner=meta["owner"], dropped=meta["dropped"])


def write_csv(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def validate_targets(rows, result, worker_pids, command_pid=None):
    """Cross-check workload-reported identities; absent whole lifecycles fail."""
    creates = {r["pid"]: r["ppid"] for r in rows if r["event"] == "CREATE"}
    roots = [pid for pid, parent in creates.items() if parent == result["owner"]]
    workers = set(worker_pids)
    if len(roots) != 1 or (command_pid is not None and roots[0] != command_pid):
        raise ValueError("Missing or unexpected command process")
    root = roots[0]
    if (len(workers) != len(worker_pids) or root in workers or
            any(creates.get(pid) != root for pid in workers) or
            set(result["completed_pids"]) != workers | {root}):
        raise ValueError("Missing/unexpected worker lifecycle or wrong parent")
    result["command_pid"] = root
    result["workload_pids"] = sorted(workers)
