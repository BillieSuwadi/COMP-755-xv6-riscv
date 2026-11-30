"""Real QEMU integration tests; run with python3 -m unittest discover -s tests -v."""
import csv
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from xv6_runner import Run
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase/phase1/scripts"))
from run import parse_output

ROOT = Path(__file__).resolve().parents[1]


class PhaseRunnerTests(unittest.TestCase):
    def test_workloads_repeat_and_preserve_evidence(self):
        # Catches missing workers, ignored repetitions and false success parsing.
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "suite.json"
            config.write_text(json.dumps({
                "cpus": 1, "repetitions": 2,
                "cases": [dict(name=m, mode=m, workers=2, rounds=2,
                               work=1000, sleep_ticks=0 if m == "cpu" else 1)
                          for m in ("cpu", "sleep", "mixed")],
            }))
            proc = subprocess.run(
                ["python3", str(ROOT / "phase/phase1/scripts/run.py"),
                 "--config", str(config), "--output-root", tmp, "--verify-inputs"],
                cwd=ROOT, capture_output=True, text=True, timeout=180,
                env=dict(os.environ,SCHED_POLICY='PRIORITY'))
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            paths = list(Path(tmp).glob("*/metadata.json"))
            self.assertEqual(len(paths), 1)
            run = paths[0].parent
            meta = json.loads(paths[0].read_text())
            self.assertEqual(meta["status"], "passed")
            self.assertEqual(meta["config"]["cpus"], 1)
            self.assertIn("user/schedbench.c", meta["source_sha256"])
            self.assertEqual(meta["input_checks"], "passed")
            self.assertEqual(meta.get('policy_verified'),'RR')
            rows = list(csv.DictReader((run / "summary.csv").read_text().splitlines()))
            self.assertEqual(len(rows), 6)
            self.assertEqual({r["mode"] for r in rows}, {"cpu", "sleep", "mixed"})
            self.assertTrue(all(r["workers"] == "2" for r in rows))
            workers = list(csv.DictReader((run / "workers.csv").read_text().splitlines()))
            self.assertEqual(len(workers), 12)
            # Closed-form LCG recurrence for 2000 iterations, starting at 1.
            self.assertTrue(all(r["checksum"] == "2926278225" for r in workers))
            sleeps = [int(r["elapsed_ticks"]) for r in workers if r["role"] == "sleep"]
            self.assertTrue(sleeps and all(n >= 2 for n in sleeps))
            self.assertEqual((run / "console.log").read_text().count("BENCH_OK"), 6)

    def test_rejects_impossible_worker_duration(self):
        case = dict(mode="cpu", workers=1, rounds=1, work=1, sleep_ticks=0)
        with self.assertRaises(RuntimeError):
            parse_output("WORKER pid=3 role=cpu elapsed_ticks=10 checksum=1015568748\n"
                         "BENCH_OK mode=cpu workers=1 elapsed_ticks=9\n", case)

    def test_rejects_consistently_wrong_computation(self):
        case = dict(mode="cpu", workers=2, rounds=2, work=1000, sleep_ticks=0)
        with self.assertRaises(RuntimeError):
            parse_output("WORKER pid=3 role=cpu elapsed_ticks=0 checksum=1\n"
                         "WORKER pid=4 role=cpu elapsed_ticks=0 checksum=1\n"
                         "BENCH_OK mode=cpu workers=2 elapsed_ticks=0\n", case)

    def test_upstream_failure_archives_full_guest_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            source.mkdir()
            (source / "test-xv6.py").write_text(
                "from pathlib import Path\n"
                "Path('test-xv6.out').write_text('guest failure details')\n"
                "raise SystemExit(7)\n")
            run = Run(Path(tmp) / "runs", 0, {})
            with self.assertRaises(RuntimeError):
                run.upstream(source, "usertests", 1)
            self.assertEqual((run.path / "usertests-detail.log").read_text(),
                             "guest failure details")

    def test_failed_command_preserves_exit_code_and_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Run(tmp, 1, {})
            with self.assertRaises(RuntimeError):
                run.command([sys.executable, "-c", "print('diagnostic', flush=True); raise SystemExit(7)"],
                            ROOT, "failed.log")
            self.assertEqual(run.meta["commands"][0]["returncode"], 7)
            self.assertIn("diagnostic", (run.path / "failed.log").read_text())

    def test_timeout_preserves_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Run(tmp, 1, {})
            with self.assertRaises(TimeoutError) as caught:
                run.command([sys.executable, "-c", "import time; print('started', flush=True); time.sleep(30)"],
                            ROOT, "timeout.log", timeout=0.3)
            run.finish(caught.exception)
            meta = json.loads((run.path / "metadata.json").read_text())
            self.assertEqual(meta["status"], "failed")
            self.assertTrue(meta["commands"][0]["timeout"])
            self.assertIn("started", (run.path / "timeout.log").read_text())

    def test_invalid_config_rejected_before_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text('{"cpus": 2, "repetitions": 1, "cases": []}')
            proc = subprocess.run([sys.executable, str(ROOT / "phase/phase1/scripts/run.py"),
                                   "--config", str(path), "--output-root", tmp],
                                  capture_output=True, text=True, timeout=10)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("cpus must be an integer", proc.stderr)
            self.assertFalse(list(Path(tmp).glob("*/build.log")))


if __name__ == "__main__":
    unittest.main()
