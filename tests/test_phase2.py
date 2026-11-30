"""Phase 2 contracts: real QEMU plus hand-checkable trace fixtures."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

FIXTURE = """TRACE_META version=1 capacity=8192 count=11 dropped=0 attempted=11 session=1 owner=2 start_time=10 stop_time=110 policy=RR
TRACE_CSV_BEGIN
sequence,time,ticks,cpu,pid,ppid,event,old_state,new_state,policy,priority,reason
0,10,0,0,2,1,ATTACH,RUNNING,RUNNING,RR,0,NONE
1,11,0,0,3,2,CREATE,UNUSED,USED,RR,0,NONE
2,12,0,0,3,2,READY,USED,RUNNABLE,RR,0,NONE
3,13,0,0,2,1,SLEEP,RUNNING,SLEEPING,RR,0,NONE
4,14,0,0,3,2,RUN,RUNNABLE,RUNNING,RR,0,NONE
5,15,0,0,3,2,SLEEP,RUNNING,SLEEPING,RR,0,NONE
6,100,1,0,3,2,WAKE,SLEEPING,RUNNABLE,RR,0,WAKE
7,101,1,0,3,2,RUN,RUNNABLE,RUNNING,RR,0,NONE
8,102,1,0,3,2,EXIT,RUNNING,ZOMBIE,RR,0,NONE
9,103,1,0,2,1,WAKE,SLEEPING,RUNNABLE,RR,0,WAKE
10,104,1,0,2,1,RUN,RUNNABLE,RUNNING,RR,0,NONE
TRACE_CSV_END
TRACE_END child_status=0 complete=1
"""


class TraceFormatTests(unittest.TestCase):
    def check_trace(self, text):
        from trace_format import parse_export, validate_trace
        return validate_trace(*parse_export(text))

    def test_hand_checked_lifecycle(self):
        result = self.check_trace(FIXTURE)
        self.assertTrue(result["complete"])
        self.assertEqual(result["completed_pids"], [3])

    def test_rejects_sequence_gap(self):
        with self.assertRaises(ValueError):
            self.check_trace(FIXTURE.replace("7,101,", "9,101,"))

    def test_rejects_broken_state_chain(self):
        with self.assertRaises(ValueError):
            self.check_trace(FIXTURE.replace("RUN,RUNNABLE,RUNNING", "RUN,SLEEPING,RUNNING"))

    def test_rejects_missing_exit(self):
        with self.assertRaises(ValueError):
            self.check_trace(FIXTURE.replace("EXIT,RUNNING,ZOMBIE", "PREEMPT,RUNNING,RUNNABLE").replace(
                "8,102,1,0,3,2,PREEMPT,RUNNING,RUNNABLE,RR,0,NONE",
                "8,102,1,0,3,2,PREEMPT,RUNNING,RUNNABLE,RR,0,TIMER"))

    def test_rejects_overflow_as_normal_result(self):
        with self.assertRaises(ValueError):
            self.check_trace(FIXTURE.replace("dropped=0 attempted=11", "dropped=1 attempted=12").replace(
                "complete=1", "complete=0"))

    def test_rejects_time_reversal(self):
        with self.assertRaises(ValueError):
            self.check_trace(FIXTURE.replace("7,101,", "7,99,"))

    def test_rejects_missing_expected_worker(self):
        from trace_format import parse_export, validate_trace, validate_targets
        meta, rows, end = parse_export(FIXTURE)
        result = validate_trace(meta, rows, end)
        # PID 3 has a complete command lifecycle, but the workload reported a
        # worker PID 4 whose entire CREATE-to-EXIT sequence is absent.
        with self.assertRaises(ValueError):
            validate_targets(rows, result, [4])


class Phase2Integration(unittest.TestCase):
    def test_trace_lifecycle_api_and_overflow(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config.json"
            config.write_text(json.dumps({"cpus": 1, "repetitions": 1, "capacity": 8192,
                "cases": [dict(name=m, mode=m, workers=2, rounds=2, work=1000,
                               sleep_ticks=0 if m == "cpu" else 1)
                          for m in ("cpu", "sleep", "mixed")]}))
            result = subprocess.run([sys.executable, str(ROOT / "phase/phase2/scripts/run.py"),
                                     "--config", str(config), "--output-root", tmp],
                                    cwd=ROOT, capture_output=True, text=True, timeout=180,
                                    env=dict(os.environ,SCHED_POLICY='PRIORITY'))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            paths = list(Path(tmp).glob("*/metadata.json"))
            self.assertEqual(len(paths), 1)
            run = paths[0].parent
            meta = json.loads(paths[0].read_text())
            self.assertEqual(meta["status"], "passed")
            self.assertEqual(meta["api_tests"], "passed")
            self.assertEqual(meta["overflow_test"], "passed (incomplete trace rejected)")
            self.assertEqual(meta["validated_traces"], 4)
            pilot = json.loads((run / "pilot-validation.json").read_text())
            self.assertEqual(pilot["complete"], True)
            self.assertEqual(json.loads((run/'pilot-meta.json').read_text())['meta']['policy'],'RR')
            self.assertGreaterEqual(pilot["event_counts"]["SLEEP"], 1)
            self.assertGreaterEqual(pilot["event_counts"]["WAKE"], 1)
            self.assertEqual(len(list(run.glob("*.csv"))), 5)


if __name__ == "__main__":
    unittest.main()
