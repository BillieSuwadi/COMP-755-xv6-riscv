#!/usr/bin/env python3
"""Build and run unchanged-RR benchmark cases in an isolated source copy."""
import argparse
import csv
import json
from pathlib import Path
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from xv6_runner import Qemu, Run, snapshot


def load_config(path):
    config = json.loads(Path(path).read_text())
    def integer(obj, key, low, high):
        value = obj.get(key)
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f"{key} must be an integer in [{low}, {high}]")
        return value
    integer(config, "cpus", 1, 1)
    integer(config, "repetitions", 1, 20)
    if not isinstance(config.get("cases"), list) or not config["cases"]:
        raise ValueError("cases must be a nonempty list")
    names = set()
    for case in config["cases"]:
        name = case.get("name", "")
        if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+", name) or name in names:
            raise ValueError("case names must be unique and contain letters, digits, _ or -")
        names.add(name)
        if case.get("mode") not in ("cpu", "sleep", "mixed"):
            raise ValueError("mode must be cpu, sleep or mixed")
        workers = integer(case, "workers", 1, 8)
        integer(case, "rounds", 1, 1000)
        integer(case, "work", 1, 10000000)
        ticks = integer(case, "sleep_ticks", 0, 100)
        if "priorities" in case:
            values = case["priorities"]
            if (not isinstance(values, list) or len(values) != workers or
                    any(type(p) is not int or not 0 <= p <= 31 for p in values)):
                raise ValueError("priorities must contain one integer in [0,31] per worker")
        if (case["mode"] == "cpu" and ticks != 0 or
                case["mode"] != "cpu" and ticks == 0 or
                case["mode"] == "mixed" and workers < 2):
            raise ValueError("cpu needs zero sleep_ticks; sleep/mixed need positive ticks; mixed needs >=2 workers")
    return config


def benchmark_command(case):
    text = "schedbench {mode} {workers} {rounds} {work} {sleep_ticks}".format(**case)
    if "priorities" in case:
        text += " " + ",".join(map(str, case["priorities"]))
    return text


def expected_checksum(iterations):
    # Exponentiate the affine LCG transformation, O(log(iterations)).
    a, c, state, mask = 1664525, 1013904223, 1, 0xffffffff
    while iterations:
        if iterations & 1:
            state = (a * state + c) & mask
        c = ((a + 1) * c) & mask
        a = (a * a) & mask
        iterations >>= 1
    return state


def parse_output(output, case):
    rows = re.findall(r"^WORKER pid=(\d+) role=(cpu|sleep) elapsed_ticks=(\d+) checksum=(\d+)(?: index=(\d+) priority=(\d+))?$",
                      output, re.MULTILINE)
    completed = re.findall(r"^BENCH_OK mode=(\w+) workers=(\d+) elapsed_ticks=(\d+)$",
                           output, re.MULTILINE)
    if ("BENCH_ERROR" in output or len(completed) != 1 or
            completed[0][:2] != (case["mode"], str(case["workers"])) or
            len(rows) != case["workers"] or len({r[0] for r in rows}) != len(rows)):
        raise RuntimeError("Incomplete or invalid benchmark result; see console.log")
    expected_sleep = (case["workers"] if case["mode"] == "sleep" else
                      case["workers"] // 2 if case["mode"] == "mixed" else 0)
    if (sum(r[1] == "sleep" for r in rows) != expected_sleep or
            any(int(r[3]) != expected_checksum(case["rounds"] * case["work"]) for r in rows) or
            any(int(r[2]) > int(completed[0][2]) for r in rows) or
            any(r[1] == "sleep" and int(r[2]) < case["rounds"] * case["sleep_ticks"] for r in rows)):
        raise RuntimeError("Worker roles, fixed-work checksums or sleep duration invalid")
    indexed = [r for r in rows if r[4] != ""]
    if indexed or "priorities" in case:
        if len(indexed) != len(rows) or {int(r[4]) for r in rows} != set(range(case['workers'])):
            raise RuntimeError("Missing/duplicate worker index")
        for row in rows:
            index, priority = int(row[4]), int(row[5])
            expected = case.get('priorities', [16]*case['workers'])[index]
            role = 'sleep' if case['mode']=='sleep' or case['mode']=='mixed' and index%2 else 'cpu'
            if priority != expected or row[1] != role:
                raise RuntimeError("Worker priority or indexed role disagrees with configuration")
    return int(completed[0][2]), rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "phase/phase1/configs/suite.json")
    parser.add_argument("--output-root", type=Path, default=ROOT / "phase/phase1/runs")
    parser.add_argument("--verify-inputs", action="store_true", help="also check rejected xv6 arguments")
    parser.add_argument("--upstream-tests", action="store_true", help="run full usertests on this source snapshot after benchmarks")
    parser.add_argument("--timeout", type=int, default=120, help="seconds per benchmark")
    args = parser.parse_args()
    run = None
    try:
        config = load_config(args.config)
        if args.timeout < 1:
            raise ValueError("timeout must be positive")
        run = Run(args.output_root, 1, config)
        run.meta["scheduler"] = "RR (explicit build/boot selection)"
        run.meta["timeout_seconds"] = args.timeout
        run.check_tools()
        (run.path / "config.json").write_text(json.dumps(config, indent=2) + "\n")
        with tempfile.TemporaryDirectory(prefix="xv6-phase1-") as tmp:
            snapshot(tmp, run)
            run.command(["make", "SCHED_POLICY=RR", "kernel/kernel", "fs.img"], tmp, "build.log")
            if (Path(tmp)/'user/schedtest.c').exists():
                with Qemu(tmp,run,1,policy='RR') as probe:
                    probe.read_until_prompt(30)
                    output=probe.command('schedtest')
                    if 'SCHEDTEST_OK policy=RR' not in output:
                        raise RuntimeError('RR policy verification failed')
                run.meta['policy_verified']='RR'
            with (run.path / "summary.csv").open("w", newline="") as summary, \
                    (run.path / "workers.csv").open("w", newline="") as workers:
                totals = csv.writer(summary)
                details = csv.writer(workers)
                totals.writerow(["case", "repetition", "mode", "workers", "rounds", "work", "sleep_ticks", "elapsed_ticks"])
                details.writerow(["case", "repetition", "pid", "role", "elapsed_ticks", "checksum", "index", "priority"])
                for case in config["cases"]:
                    for repeat in range(1, config["repetitions"] + 1):
                        # Fresh boot per repetition, same immutable starting disk contents.
                        with Qemu(tmp, run, 1, policy='RR') as vm:
                            vm.read_until_prompt(30)
                            command = benchmark_command(case)
                            elapsed, rows = parse_output(vm.command(command, args.timeout), case)
                        totals.writerow([case["name"], repeat, case["mode"], case["workers"],
                                         case["rounds"], case["work"], case["sleep_ticks"], elapsed])
                        details.writerows([case["name"], repeat, *row] for row in rows)
                        summary.flush()
                        workers.flush()
                        print(f"{case['name']} repetition {repeat}: passed ({elapsed} ticks)", flush=True)
                if args.verify_inputs:
                    invalid = ["", "invalid 2 2 1000 1", "cpu 0 2 1000 0", "cpu 9 2 1000 0",
                               "cpu 2 0 1000 0", "cpu 2 2 -1 0", "cpu 2 2 9999999999999999 0",
                               "sleep 2 2 1000 0", "mixed 1 2 1000 1", "cpu 2 2 1000 1",
                               "cpu 2 2 1000 0 4", "cpu 2 2 1000 0 4,32", "cpu 2 2 1000 0 4,-1",
                               "cpu 2 2 1000 0 4,16,28"]
                    with Qemu(tmp, run, 1, policy='RR') as vm:
                        vm.read_until_prompt(30)
                        for text in invalid:
                            out = vm.command("schedbench " + text)
                            if "BENCH_ERROR usage:" not in out or "BENCH_OK" in out:
                                raise RuntimeError(f"Invalid arguments accepted: {text}")
                    run.meta["input_checks"] = "passed"
            if args.upstream_tests:
                run.upstream(tmp, "usertests", 1, policy='RR')
                run.meta["upstream_usertests"] = "passed"
        run.finish()
        return 0
    except (Exception, KeyboardInterrupt) as error:
        if run:
            run.finish(error)
        print(f"FAILED: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
