#!/usr/bin/env python3
"""Revalidate the original tagged baseline, never the modified working tree."""
import argparse
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from xv6_runner import Qemu, Run, snapshot

BASELINE = "fa2ddcb7ca87a77af579380a6eafd5aff163b44f"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("smoke", "usertests", "crash", "all"), default="smoke")
    parser.add_argument("--cpus", type=int, choices=range(1, 9), default=1)
    parser.add_argument("--output-root", type=Path, default=ROOT / "phase/phase0/runs")
    args = parser.parse_args()
    run = None
    try:
        run = Run(args.output_root, 0, dict(suite=args.suite, cpus=args.cpus, baseline=BASELINE))
        run.check_tools()
        with tempfile.TemporaryDirectory(prefix="xv6-phase0-") as tmp:
            snapshot(tmp, run, baseline="baseline-xv6-verified")
            if run.meta["source_commit"] != BASELINE:
                raise RuntimeError("Baseline tag differs from recorded MIT revision")
            run.command(["make", "clean"], tmp, "clean.log")
            run.command(["make"], tmp, "build-kernel.log")
            run.command(["make", "fs.img"], tmp, "build-fs.log")
            with Qemu(tmp, run, args.cpus) as vm:
                output = vm.read_until_prompt(30)
                if "init: starting sh" not in output:
                    raise RuntimeError("Missing init boot evidence")
                if "fork test OK" not in vm.command("forktest"):
                    raise RuntimeError("forktest failed")
            run.meta["smoke"] = "passed"
            run.save()
            # Do not stop after an upstream failure: preserve every selected result.
            failures = []
            suites = ["usertests", "crash"] if args.suite == "all" else [args.suite]
            for suite in suites:
                if suite == "smoke":
                    continue
                try:
                    run.upstream(tmp, suite, args.cpus)
                except (RuntimeError, TimeoutError) as error:
                    failures.append(str(error))
            if failures:
                raise RuntimeError("; ".join(failures))
        run.finish()
        return 0
    except (Exception, KeyboardInterrupt) as error:
        if run:
            run.finish(error)
        print(f"FAILED: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
