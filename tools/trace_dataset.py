"""Strictly load Phase 2 CSV/meta plus independently captured target identities."""
import json
from pathlib import Path

from trace_format import parse_csv, validate_trace, validate_targets


def read_json(path):
    def nonfinite(value):
        raise ValueError(f"Non-standard JSON number: {value}")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate JSON key: {key}")
            result[key] = value
        return result
    try:
        return json.loads(Path(path).read_text(), object_pairs_hook=unique, parse_constant=nonfinite)
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error


def load_trace_pair(csv_path, metadata_path):
    pair = read_json(metadata_path)
    if not isinstance(pair, dict) or set(pair) != {"meta", "end"}:
        raise ValueError(f"{metadata_path}: expected meta/end objects")
    meta, end = pair["meta"], pair["end"]
    if not isinstance(meta, dict) or not isinstance(end, dict):
        raise ValueError("Trace metadata must be objects")
    for key, value in meta.items():
        if (key == "policy" and value not in ("RR","PRIORITY","AGING")) or (key != "policy" and type(value) is not int):
            raise ValueError(f"Invalid metadata field: {key}")
    if any(type(v) is not int for v in end.values()):
        raise ValueError("Trace end fields must be integers")
    rows = parse_csv(Path(csv_path).read_text())
    validate_trace(meta, rows, end)
    return meta, rows, end


def load_dataset(root, stem, expected_workers):
    root = Path(root)
    csv_path = root / (stem + ".csv")
    meta_path = root / (stem + "-meta.json")
    witness_path = root / (stem + "-validation.json")
    meta, rows, end = load_trace_pair(csv_path, meta_path)
    witness = read_json(witness_path)
    workers = witness.get("workload_pids") if isinstance(witness, dict) else None
    command = witness.get("command_pid") if isinstance(witness, dict) else None
    if (not isinstance(workers, list) or len(workers) != expected_workers or
            any(type(pid) is not int or pid <= 0 for pid in workers) or
            type(command) is not int or command <= 0 or witness.get("complete") is not True):
        raise ValueError(f"{stem}: invalid independent worker identity manifest")
    result = validate_trace(meta, rows, end)
    validate_targets(rows, result, workers, command_pid=command)
    if (witness.get("owner") != meta["owner"] or witness.get("event_count") != len(rows) or
            witness.get("completed_pids") != result["completed_pids"]):
        raise ValueError(f"{stem}: independent validation metadata disagrees with current trace")
    return dict(meta=meta, rows=rows, end=end, worker_pids=workers, command_pid=command,
                files=[csv_path, meta_path, witness_path])
