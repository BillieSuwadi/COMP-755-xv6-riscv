#!/usr/bin/env python3
"""Phase 2 API tests, hand-checkable pilot, workload traces and regressions."""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from xv6_runner import Qemu, Run, snapshot
from trace_format import parse_export, validate_trace, validate_targets, write_csv

# Reuse the tested Phase 1 workload/config contract without duplicating it.
spec = importlib.util.spec_from_file_location("phase1_runner", ROOT / "phase/phase1/scripts/run.py")
phase1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(phase1)


def capture(vm, run, name, command, capacity, expect_overflow=False, case=None, timeout=180):
    output = vm.command(f"tracebench {capacity} {command}", timeout)
    (run.path / (name + ".log")).write_text(output)
    meta, rows, end = parse_export(output)
    if meta['policy'] != 'RR':
        raise ValueError('Phase 2 entry must record RR data')
    # Save raw evidence before rejecting incomplete or invalid data.
    (run.path / (name + "-meta.json")).write_text(json.dumps(dict(meta=meta, end=end), indent=2) + "\n")
    write_csv(run.path / (name + ".csv"), rows)
    if expect_overflow:
        try:
            validate_trace(meta, rows, end)
        except ValueError as error:
            if "dropped events" not in str(error):
                raise
        else:
            raise RuntimeError("Overflow trace was incorrectly accepted")
        result = validate_trace(meta, rows, end, allow_incomplete=True)
        if result["complete"]:
            raise RuntimeError("Overflow test did not overflow")
    else:
        result = validate_trace(meta, rows, end)
    if case:
        _, workers = phase1.parse_output(output, case)
        validate_targets(rows, result, [int(worker[0]) for worker in workers])
    if name == "pilot":
        match = re.search(r"TRACECASE parent=(\d+) child=(\d+) OK", output)
        if not match:
            raise RuntimeError("Missing pilot completion")
        parent, child = map(int, match.groups())
        validate_targets(rows, result, [child], command_pid=parent)
        child_rows = [r for r in rows if r["pid"] == child]
        types = [r["event"] for r in child_rows]
        if (types[:3] != ["CREATE", "READY", "RUN"] or types[-1] != "EXIT" or
                not all(t in types for t in ("SLEEP", "WAKE"))):
            raise RuntimeError("Pilot child lifecycle differs from fork/pause/exit")
        result["pilot_parent"] = parent
        result["pilot_child"] = child
        result["pilot_child_events"] = types
    (run.path / (name + "-validation.json")).write_text(json.dumps(result, indent=2) + "\n")
    print(f"{name}: count={meta['count']} dropped={meta['dropped']} complete={result['complete']}", flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "phase/phase2/configs/suite.json")
    parser.add_argument("--output-root", type=Path, default=ROOT / "phase/phase2/runs")
    parser.add_argument("--upstream-tests", action="store_true", help="full usertests with tracing disabled and enabled")
    args = parser.parse_args()
    run = None
    try:
        config = phase1.load_config(args.config)
        capacity = config.get("capacity")
        if type(capacity) is not int or not 1 <= capacity <= 8192:
            raise ValueError("capacity must be in [1,8192]")
        run = Run(args.output_root, 2, config)
        run.check_tools()
        run.meta["scheduler"] = "upstream RR selection, observation hooks only"
        (run.path / "config.json").write_text(json.dumps(config, indent=2) + "\n")
        with tempfile.TemporaryDirectory(prefix="xv6-phase2-") as tmp:
            snapshot(tmp, run)
            run.command(["make", "SCHED_POLICY=RR", "kernel/kernel", "fs.img"], tmp, "build.log")
            with Qemu(tmp, run, 1, policy='RR') as vm:
                vm.read_until_prompt(30)
                output = vm.command("tracetest", 60)
                (run.path / "api-tests.log").write_text(output)
                if "TRACETEST_OK" not in output or "TRACETEST_FAIL" in output:
                    raise RuntimeError("Trace interface tests failed")
                run.meta["api_tests"] = "passed"
                capture(vm, run, "pilot", "tracecase", capacity)
                run.meta["validated_traces"] = 1
                capture(vm, run, "overflow", "tracecase", 4, expect_overflow=True)
                run.meta["overflow_test"] = "passed (incomplete trace rejected)"
            for case in config["cases"]:
                for rep in range(1, config["repetitions"] + 1):
                    with Qemu(tmp, run, 1, policy='RR') as vm:
                        vm.read_until_prompt(30)
                        command = phase1.benchmark_command(case)
                        capture(vm, run, f"{case['name']}-{rep}", command, capacity, case=case)
                        run.meta["validated_traces"] += 1
                        run.save()
            if args.upstream_tests:
                run.upstream(tmp, "usertests", 1, policy='RR')
                run.meta["upstream_disabled"] = "passed"
                # Full usertests generates far more than 8192 events. Overflow is
                # expected here; success criterion is guest ALL TESTS PASSED.
                with Qemu(tmp, run, 1, policy='RR') as vm:
                    vm.read_until_prompt(30)
                    output = vm.command("tracebench 8192 usertests", 900)
                    (run.path / "usertests-enabled.log").write_text(output)
                    if "ALL TESTS PASSED" not in output:
                        raise RuntimeError("Enabled-tracing usertests failed")
                    meta, rows, end = parse_export(output)
                    # usertests intentionally kills/reparents trace descendants;
                    # this regression is not an analysable scheduling experiment.
                    if end["child_status"] != 0 or meta["count"] != len(rows):
                        raise RuntimeError("Invalid enabled regression export")
                    run.meta["upstream_enabled"] = dict(status="passed", dropped=meta["dropped"],
                                                       usable_for_metrics=False)
            run.finish()
        return 0
    except (Exception, KeyboardInterrupt) as error:
        if run:
            run.finish(error)
        print(f"FAILED: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
