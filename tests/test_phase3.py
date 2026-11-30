"""Independent, hand-calculated scheduling metric examples and CLI checks."""
import csv
import contextlib
import importlib.util
import io
import json
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

STATES = {"ATTACH": ("RUNNING", "RUNNING"), "CREATE": ("UNUSED", "USED"),
          "READY": ("USED", "RUNNABLE"), "RUN": ("RUNNABLE", "RUNNING"),
          "PREEMPT": ("RUNNING", "RUNNABLE"), "SLEEP": ("RUNNING", "SLEEPING"),
          "WAKE": ("SLEEPING", "RUNNABLE"), "EXIT": ("RUNNING", "ZOMBIE")}


def fixture(events, parents=None):
    """Events and expected metrics below are hand-authored, not production-built."""
    parents = parents or {1: 0, 2: 1, 3: 1}
    rows = []
    for seq, (time, pid, kind) in enumerate(events):
        old, new = STATES[kind]
        rows.append(dict(sequence=seq, time=time, ticks=time // 10, cpu=0, pid=pid,
                         ppid=parents[pid], event=kind, old_state=old, new_state=new,
                         policy="RR", priority=0,
                         reason="TIMER" if kind == "PREEMPT" else "WAKE" if kind == "WAKE" else "NONE"))
    meta = dict(version=1, capacity=8192, count=len(rows), dropped=0,
                attempted=len(rows), session=1, owner=1, start_time=events[0][0],
                stop_time=events[-1][0] + 1, policy="RR")
    return meta, rows, dict(child_status=0, complete=1)


IMMEDIATE = [(1,1,"ATTACH"), (2,2,"CREATE"), (2,2,"READY"), (2,1,"SLEEP"),
             (2,2,"RUN"), (7,2,"EXIT"), (7,1,"WAKE"), (7,1,"RUN")]
COMPLEX = [(1,1,"ATTACH"), (2,2,"CREATE"), (3,2,"READY"), (3,1,"SLEEP"),
           (5,2,"RUN"), (8,2,"PREEMPT"), (12,2,"RUN"), (15,2,"SLEEP"),
           (20,2,"WAKE"), (22,2,"RUN"), (26,2,"EXIT"), (26,1,"WAKE"), (26,1,"RUN")]
OVERLAP = [(1,1,"ATTACH"), (2,2,"CREATE"), (2,2,"READY"),
           (2,3,"CREATE"), (2,3,"READY"), (2,1,"SLEEP"),
           (2,2,"RUN"), (4,2,"PREEMPT"), (4,3,"RUN"), (8,3,"EXIT"),
           (8,2,"RUN"), (12,2,"EXIT"), (12,1,"WAKE"), (12,1,"RUN")]


class MetricTests(unittest.TestCase):
    def analyze(self, events, workers=(2,), threshold=4):
        from metrics import analyze_trace
        return analyze_trace(*fixture(events), worker_pids=list(workers), ready_wait_threshold=threshold)

    def test_immediate_run_and_same_tick(self):
        result = self.analyze(IMMEDIATE)
        self.assertEqual(len(result["processes"]), 1)  # controller excluded
        p = result["processes"][0]
        for field, expected in dict(response_time=0, waiting_time=0, runtime_time=5,
                                    sleeping_time=0, setup_time=0, turnaround_time=5,
                                    dispatch_count=1, deschedule_count=1,
                                    scheduler_context_switch_edges=2, runtime_ticks=0).items():
            self.assertEqual(p[field], expected, field)
        self.assertIsNone(result["summary"]["worker_jain_ticks"])

    def test_preemption_sleep_waiting_and_setup(self):
        result = self.analyze(COMPLEX)
        p = result["processes"][0]
        for field, expected in dict(response_time=3, waiting_time=8, runtime_time=10,
                                    sleeping_time=5, setup_time=1, turnaround_time=24,
                                    max_ready_wait_time=4, ready_interval_count=3,
                                    dispatch_count=3, deschedule_count=3, preempt_count=1,
                                    scheduler_context_switch_edges=6, turnaround_ticks=2,
                                    waiting_ticks=1, sleeping_ticks=1).items():
            self.assertEqual(p[field], expected, field)
        self.assertTrue(p["long_ready_wait"])
        self.assertEqual(result["summary"]["long_wait_pids"], [2])

    def test_overlapping_process_shares_fairness_and_throughput(self):
        result = self.analyze(OVERLAP, (2,3))
        p, q = result["processes"]
        self.assertEqual((p["runtime_time"], p["waiting_time"], p["response_time"]), (6,4,0))
        self.assertEqual((q["runtime_time"], q["waiting_time"], q["response_time"]), (4,2,2))
        self.assertEqual((p["worker_share_pct"], q["worker_share_pct"]), (60.0,40.0))
        self.assertAlmostEqual(result["summary"]["worker_jain_time"], 25/26)
        self.assertEqual(result["summary"]["worker_window_time"], 10)
        self.assertAlmostEqual(result["summary"]["worker_throughput_per_time_unit"], 0.2)

    def test_zero_duration_has_no_nan_or_infinite_share(self):
        events = [(1,pid,kind) for _,pid,kind in IMMEDIATE]
        result = self.analyze(events)
        self.assertIsNone(result["summary"]["worker_jain_time"])
        self.assertIsNone(result["summary"]["worker_throughput_per_time_unit"])
        self.assertIsNone(result["processes"][0]["worker_share_pct"])
        json.dumps(result, allow_nan=False)

    def test_worker_population_excludes_other_complete_targets(self):
        result = self.analyze(OVERLAP, (2,))
        p, q = result["processes"]
        self.assertEqual(p["worker_share_pct"], 100.0)
        self.assertEqual(p["target_share_pct"], 60.0)
        self.assertIsNone(q["worker_share_pct"])
        self.assertEqual(result["summary"]["worker_jain_time"], 1.0)

    def test_long_wait_threshold_is_explicit(self):
        self.assertFalse(self.analyze(COMPLEX, threshold=5)["processes"][0]["long_ready_wait"])

    def test_overflow_rejected(self):
        from metrics import analyze_trace
        meta, rows, end = fixture(IMMEDIATE)
        meta.update(capacity=len(rows), dropped=1, attempted=len(rows)+1)
        end["complete"] = 0
        with self.assertRaises(ValueError):
            analyze_trace(meta, rows, end, worker_pids=[2])

    def test_incomplete_process_rejected(self):
        from metrics import analyze_trace
        meta, rows, end = fixture(COMPLEX[:-3])
        with self.assertRaises(ValueError):
            analyze_trace(meta, rows, end, worker_pids=[2])

    def test_unobserved_worker_rejected(self):
        from metrics import analyze_trace
        with self.assertRaises(ValueError):
            analyze_trace(*fixture(IMMEDIATE), worker_pids=[3])


class DatasetTests(unittest.TestCase):
    def test_duplicate_json_fields_rejected(self):
        from trace_dataset import read_json
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "duplicate.json"
            path.write_text('{"count": 1, "count": 2}')
            with self.assertRaises(ValueError):
                read_json(path)

    def test_nonfinite_json_numbers_rejected(self):
        from trace_dataset import read_json
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nan.json"
            path.write_text('{"value": NaN}')
            with self.assertRaises(ValueError):
                read_json(path)

    def test_malformed_csv_columns_rejected(self):
        from trace_dataset import load_trace_pair
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.csv"
            lines = (ROOT / "phase/phase3/fixtures/immediate.csv").read_text().splitlines()
            lines[1] += ",unexpected"
            path.write_text("\n".join(lines) + "\n")
            with self.assertRaises(ValueError):
                load_trace_pair(path, ROOT / "phase/phase3/fixtures/immediate-meta.json")

    def test_embedded_console_marker_does_not_hide_trailing_csv(self):
        from trace_dataset import load_trace_pair
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.csv"
            path.write_text((ROOT / "phase/phase3/fixtures/immediate.csv").read_text() +
                            "TRACE_CSV_END\nmalformed,trailing,csv\n")
            with self.assertRaises(ValueError):
                load_trace_pair(path, ROOT / "phase/phase3/fixtures/immediate-meta.json")

    def test_unterminated_csv_quote_rejected(self):
        from trace_dataset import load_trace_pair
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.csv"
            text = (ROOT / "phase/phase3/fixtures/immediate.csv").read_text().rstrip("\n")
            path.write_text(text.removesuffix("NONE") + '"NONE')
            with self.assertRaisesRegex(ValueError, "Malformed CSV"):
                load_trace_pair(path, ROOT / "phase/phase3/fixtures/immediate-meta.json")

    def test_missing_entire_worker_rejected_by_independent_manifest(self):
        from trace_dataset import load_dataset
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = ROOT / "phase/phase2/results"
            witness = json.loads((source / "cpu-1-validation.json").read_text())
            workers = set(witness["workload_pids"])
            rows = list(csv.DictReader((source / "cpu-1.csv").read_text().splitlines()))
            kept = [r for r in rows if int(r["pid"]) not in workers]
            for n, row in enumerate(kept):
                row["sequence"] = n
            with (folder / "cpu-1.csv").open("w", newline="") as out:
                writer = csv.DictWriter(out, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(kept)
            pair = json.loads((source / "cpu-1-meta.json").read_text())
            pair["meta"]["count"] = pair["meta"]["attempted"] = len(kept)
            (folder / "cpu-1-meta.json").write_text(json.dumps(pair))
            (folder / "cpu-1-validation.json").write_text(json.dumps(witness))
            with self.assertRaisesRegex(ValueError, "worker lifecycle"):
                load_dataset(folder, "cpu-1", 3)


class Phase3CLI(unittest.TestCase):
    def test_late_plot_failure_does_not_publish_metrics(self):
        spec = importlib.util.spec_from_file_location("phase3_failure_test", ROOT / "phase/phase3/scripts/run.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp:
            # A rendering dependency may fail after arithmetic succeeded.
            # Exercise real input/metric/filesystem handling; only force that failure.
            with patch.object(sys, "argv", ["run.py", "--output-root", tmp]), \
                    patch.object(module, "plot_timeline", side_effect=RuntimeError("plot dependency failed")), \
                    contextlib.redirect_stderr(io.StringIO()):
                code = module.main()
            self.assertEqual(code, 1)
            paths = list(Path(tmp).glob("*/metadata.json"))
            self.assertEqual(json.loads(paths[0].read_text())["status"], "failed")
            for name in ("process_metrics.csv", "experiment_summary.csv", "intervals.csv", "analysis.json"):
                self.assertFalse((paths[0].parent / name).exists(), name)

    def test_archived_dataset_analysis_and_timeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run([sys.executable, str(ROOT / "phase/phase3/scripts/run.py"),
                                   "--output-root", tmp], cwd=ROOT, capture_output=True,
                                  text=True, timeout=90)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            paths = list(Path(tmp).glob("*/metadata.json"))
            self.assertEqual(len(paths), 1)
            run = paths[0].parent
            meta = json.loads(paths[0].read_text())
            self.assertEqual(meta["status"], "passed")
            self.assertEqual(meta["accepted_traces"], 10)
            self.assertEqual(meta["overflow_rejected"], True)
            records = list(csv.DictReader((run / "process_metrics.csv").read_text().splitlines()))
            self.assertEqual(len(records), 41)
            self.assertEqual(sum(row["role"] == "worker" for row in records), 31)
            for name in ("pilot", "cpu-1", "sleep-1", "mixed-1"):
                self.assertGreater((run / (name + "-timeline.svg")).stat().st_size, 1000)
                self.assertGreater((run / (name + "-timeline.png")).stat().st_size, 1000)

    def test_corrupt_dataset_does_not_publish_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "input"
            shutil.copytree(ROOT / "phase/phase2/results", source)
            path = source / "cpu-1.csv"
            lines = path.read_text().splitlines()
            path.write_text("\n".join(lines[:-1]) + "\n")
            proc = subprocess.run([sys.executable, str(ROOT / "phase/phase3/scripts/run.py"),
                                   "--input-root", str(source), "--output-root", str(Path(tmp) / "out")],
                                  cwd=ROOT, capture_output=True, text=True, timeout=30)
            self.assertNotEqual(proc.returncode, 0)
            paths = list((Path(tmp) / "out").glob("*/metadata.json"))
            self.assertEqual(len(paths), 1)
            self.assertEqual(json.loads(paths[0].read_text())["status"], "failed")
            self.assertFalse((paths[0].parent / "process_metrics.csv").exists())


if __name__ == "__main__":
    unittest.main()
