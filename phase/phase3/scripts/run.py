#!/usr/bin/env python3
"""Validate hand calculations and analyze archived Phase 2 RR traces."""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from xv6_runner import Run
from trace_dataset import read_json, load_trace_pair, load_dataset
from metrics import analyze_trace
from visualize import plot_timeline


def save_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


def save_csv(path, rows):
    if not rows:
        raise ValueError(f"No rows for {path.name}")
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows({k: json.dumps(v) if isinstance(v, (list, dict)) else v for k, v in row.items()}
                         for row in rows)


def handchecks():
    folder = ROOT / "phase/phase3/fixtures"
    expected = read_json(folder / "expected.json")
    checks = []
    for name, expectation in expected.items():
        result = analyze_trace(*load_trace_pair(folder / (name + ".csv"), folder / (name + "-meta.json")),
                               worker_pids=expectation["worker_pids"],
                               ready_wait_threshold=expectation["ready_wait_threshold"])
        processes = {str(p["pid"]): p for p in result["processes"]}
        for pid, wanted in expectation["processes"].items():
            for field, value in wanted.items():
                actual = processes[pid][field]
                equal = math.isclose(actual, value, rel_tol=1e-12, abs_tol=1e-12) if type(value) is float else actual == value
                checks.append(dict(fixture=name, pid=pid, metric=field, expected=value, actual=actual, passed=equal))
        for field, value in expectation["summary"].items():
            actual = result["summary"][field]
            equal = math.isclose(actual, value, rel_tol=1e-12, abs_tol=1e-12) if type(value) is float else actual == value
            checks.append(dict(fixture=name, pid="cohort", metric=field, expected=value, actual=actual, passed=equal))
    if any(not c["passed"] for c in checks):
        raise ValueError(f"Hand calculation mismatch: {[c for c in checks if not c['passed']]}")
    return checks


def load_config(path):
    config = read_json(path)
    if not isinstance(config, dict) or config.get("cpus") != 1 or type(config.get("cpus")) is not int:
        raise ValueError("Only integer cpus=1 is supported")
    cases = config.get("cases")
    if (not isinstance(cases, list) or not cases or any(c not in ("pilot", "cpu", "sleep", "mixed") for c in cases)
            or len(set(cases)) != len(cases)):
        raise ValueError("cases must be unique pilot/cpu/sleep/mixed names")
    if type(config.get("repetitions")) is not int or not 1 <= config["repetitions"] <= 20:
        raise ValueError("repetitions must be in [1,20]")
    if type(config.get("ready_wait_threshold_time")) is not int or config["ready_wait_threshold_time"] < 1:
        raise ValueError("ready_wait_threshold_time must be positive")
    if type(config.get("plot_timelines")) is not bool:
        raise ValueError("plot_timelines must be boolean")
    return config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, default=ROOT / "phase/phase2/results")
    parser.add_argument("--config", type=Path, default=ROOT / "phase/phase3/configs/suite.json")
    parser.add_argument("--output-root", type=Path, default=ROOT / "phase/phase3/runs")
    args = parser.parse_args()
    run = None
    published = []
    try:
        config = load_config(args.config)
        run = Run(args.output_root.resolve(), 3, config)
        run.meta["python_version"] = platform.python_version()
        run.meta["time_units"] = {"time": "raw RISC-V time CSR counts", "ticks": "uptime ticks"}
        run.meta["input_root"] = str(args.input_root.resolve())
        run.meta["inputs_sha256"] = {}
        files = [*(ROOT / "tools").glob("*.py"), Path(__file__).resolve(), args.config.resolve(),
                 *(ROOT / "phase/phase3/fixtures").iterdir()]
        run.meta["analyzer_sha256"] = {str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p):
                                       hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(set(files)) if p.is_file()}
        run.save()
        def archive(path, relative):
            destination = run.path / "inputs" / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, destination)
            run.meta["inputs_sha256"][relative] = hashlib.sha256(destination.read_bytes()).hexdigest()
        source_meta = read_json(args.input_root / "metadata.json")
        source_config = read_json(args.input_root / "config.json")
        if (source_meta.get("status") != "passed" or source_config != source_meta.get("config") or
                type(source_config.get("cpus")) is not int or source_config["cpus"] != 1):
            raise ValueError("Source run must be passed CPUS=1 with matching configuration")
        archive(args.input_root / "metadata.json", "source-metadata.json")
        archive(args.input_root / "config.json", "source-config.json")
        source_cases = source_config.get("cases")
        if not isinstance(source_cases, list):
            raise ValueError("Missing source workload configuration")
        cases_by_name = {c["name"]: c for c in source_cases}
        if len(cases_by_name) != len(source_cases):
            raise ValueError("Duplicate source case names")
        if type(source_config.get("repetitions")) is not int or not 1 <= source_config["repetitions"] <= 20:
            raise ValueError("Invalid source repetition count")
        # Always demonstrate rejection of the intentionally incomplete trace.
        for suffix in (".csv", "-meta.json"):
            archive(args.input_root / ("overflow" + suffix), "overflow" + suffix)
        try:
            load_trace_pair(run.path / "inputs/overflow.csv", run.path / "inputs/overflow-meta.json")
        except ValueError as error:
            if "dropped events" not in str(error):
                raise
            run.meta["overflow_rejected"] = True
            save_json(run.path / "rejections.json", {"overflow": str(error)})
        else:
            raise ValueError("Expected overflow trace to be rejected")
        checks = handchecks()
        save_csv(run.path / "handchecks.csv", checks)
        run.meta["handcheck_assertions"] = len(checks)
        results, process_rows, summary_rows, interval_rows = [], [], [], []
        for case in config["cases"]:
            repetitions = 1 if case == "pilot" else config["repetitions"]
            if case != "pilot":
                source_case = cases_by_name.get(case, {})
                if source_case.get("mode") != case or type(source_case.get("workers")) is not int:
                    raise ValueError(f"Missing/invalid source parameters for {case}")
                worker_count = source_case["workers"]
                if not 1 <= worker_count <= 8 or source_config.get("repetitions", 0) < repetitions:
                    raise ValueError("Requested repetitions or workers disagree with source")
            else:
                worker_count = 1
            for repeat in range(1, repetitions + 1):
                stem = "pilot" if case == "pilot" else f"{case}-{repeat}"
                for suffix in (".csv", "-meta.json", "-validation.json"):
                    archive(args.input_root / (stem + suffix), stem + suffix)
                loaded = load_dataset(run.path / "inputs", stem, worker_count)
                if loaded['meta']['policy'] != 'RR':
                    raise ValueError("Phase 3 entry accepts RR data only; use Phase 4 for comparisons")
                result = analyze_trace(loaded["meta"], loaded["rows"], loaded["end"],
                                       worker_pids=loaded["worker_pids"],
                                       ready_wait_threshold=config["ready_wait_threshold_time"])
                label = dict(dataset=stem, case=case, repetition=repeat)
                process_rows.extend(dict(**label, **p) for p in result["processes"])
                summary_rows.append(dict(**label, **result["summary"]))
                interval_rows.extend(dict(**label, **p) for p in result["intervals"])
                results.append((stem, case, loaded, result))
                print(f"{stem}: {len(result['processes'])} complete targets; state partition verified", flush=True)
        # Publish only after every validation, table and rendering step succeeds.
        with tempfile.TemporaryDirectory(prefix=".pending-", dir=run.path) as temporary:
            staging = Path(temporary)
            save_csv(staging / "process_metrics.csv", process_rows)
            save_csv(staging / "experiment_summary.csv", summary_rows)
            save_csv(staging / "intervals.csv", interval_rows)
            save_json(staging / "analysis.json", {stem: result for stem, _, _, result in results})
            if config["plot_timelines"]:
                os.environ.setdefault("MPLCONFIGDIR", str(run.path / "mpl-cache"))
                import matplotlib
                run.meta["matplotlib_version"] = matplotlib.__version__
                for stem, case, loaded, result in results:
                    if stem == "pilot" or stem.endswith("-1"):
                        plot_timeline(result["intervals"], result["processes"], staging / (stem + "-timeline"),
                                      loaded["meta"]["start_time"], f"RR / {stem} / CPUS=1")
            for artifact in sorted(staging.iterdir()):
                destination = run.path / artifact.name
                artifact.replace(destination)
                published.append(destination)
        run.meta["accepted_traces"] = len(results)
        run.meta["process_metric_rows"] = len(process_rows)
        run.finish()
        return 0
    except (Exception, KeyboardInterrupt) as error:
        for artifact in published:
            artifact.unlink(missing_ok=True)
        if run:
            run.finish(error)
        print(f"FAILED: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
