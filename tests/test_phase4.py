"""Priority semantics and real RR/Priority end-to-end comparison."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class Phase4Format(unittest.TestCase):
    def changed_priority_trace(self):
        from test_phase3 import fixture, IMMEDIATE
        meta, rows, end = fixture(IMMEDIATE)
        meta.update(version=2, policy="PRIORITY")
        for row in rows:
            row.update(policy="PRIORITY", priority=16)
        change = dict(rows[4], time=3, event="PRIORITY", old_state="RUNNING", new_state="RUNNING",
                      priority=4, reason="USER")
        rows.insert(5,change)
        rows[6]['priority']=4
        for n,row in enumerate(rows):row['sequence']=n
        meta['count']=meta['attempted']=len(rows)
        return meta,rows,end

    def test_priority_change_does_not_add_context_switch(self):
        from metrics import analyze_trace
        result=analyze_trace(*self.changed_priority_trace(),worker_pids=[2])
        p=result['processes'][0]
        self.assertEqual(p['runtime_time'],5)
        self.assertEqual(p['scheduler_context_switch_edges'],2)

    def test_unrecorded_priority_change_rejected(self):
        from trace_format import validate_trace
        meta,rows,end=self.changed_priority_trace()
        rows[6]['priority']=7
        with self.assertRaises(ValueError):validate_trace(meta,rows,end)

    def test_trace_assignment_must_match_independent_worker_report(self):
        from scheduler_rules import validate_worker_priorities
        _,rows,_=self.changed_priority_trace()
        with self.assertRaises(ValueError):validate_worker_priorities(rows,{2:7})
        validate_worker_priorities(rows,{2:4})

    def test_noop_priority_event_rejected(self):
        from trace_format import validate_trace
        meta,rows,end=self.changed_priority_trace()
        rows[5]['priority']=rows[6]['priority']=16
        with self.assertRaises(ValueError):validate_trace(meta,rows,end)

    def test_lower_priority_choice_is_rejected(self):
        from test_phase3 import fixture, OVERLAP
        from scheduler_rules import check_decisions
        meta,rows,end=fixture(OVERLAP)
        for row in rows:row.update(policy='PRIORITY',priority=16)
        change=dict(rows[6],time=3,event='PRIORITY',old_state='RUNNING',new_state='RUNNING',priority=4,reason='USER')
        rows.insert(7,change)
        changed=False
        for row in rows:
            if row is change:changed=True
            if changed and row['pid']==2:row['priority']=4
        with self.assertRaises(ValueError):check_decisions(rows,'PRIORITY',{2:0,3:1})


class Phase4Integration(unittest.TestCase):
    def test_both_policies_rules_and_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "suite.json"
            path.write_text(json.dumps(dict(cpus=1, repetitions=1, capacity=8192,
                ready_wait_threshold_time=2000000,
                cases=[dict(name="equal", mode="cpu", workers=3, rounds=60, work=2000000,
                            sleep_ticks=0, priorities=[16,16,16]),
                       dict(name="cpu", mode="cpu", workers=3, rounds=60, work=2000000,
                            sleep_ticks=0, priorities=[4,16,28])])) )
            proc = subprocess.run([sys.executable, str(ROOT / "phase/phase4/scripts/run.py"),
                                   "--config", str(path), "--output-root", tmp],
                                  cwd=ROOT, capture_output=True, text=True, timeout=240)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            metas = list(Path(tmp).glob("*/metadata.json"))
            self.assertEqual(len(metas), 1)
            run = metas[0].parent
            meta = json.loads(metas[0].read_text())
            self.assertEqual(meta["status"], "passed")
            self.assertEqual(meta["api_tests"], {"RR": "passed", "PRIORITY": "passed"})
            self.assertEqual(meta["validated_traces"], 4)
            rows = list(csv.DictReader((run / "comparison.csv").read_text().splitlines()))
            self.assertEqual(len(rows), 4)
            check = json.loads((run / "PRIORITY/equal-1-rules.json").read_text())
            self.assertEqual(check["priority_violations"], 0)
            self.assertGreaterEqual(check["tie_rotation_checks"], 3)


if __name__ == "__main__":
    unittest.main()
