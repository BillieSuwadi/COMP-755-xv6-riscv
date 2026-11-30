"""Phase6 evidence and no-service behavior on the archived evaluation input."""
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import URLError

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'phase/phase5/results'
SPEC = importlib.util.spec_from_file_location(
    'phase6_runner', ROOT / 'phase/phase6/scripts/run.py')
RUNNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNNER)


class Phase6Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = RUNNER.build_summary(INPUT)

    def answer_fixture(self):
        return {'answers': [
            {'id': task, 'explanation': 'test fixture', 'citations': [
                {'fact_id': key, 'value': self.summary['facts'][key]['value']}
                for key in keys]}
            for task, keys in RUNNER.REQUIRED.items()
        ]}

    def test_pressure_evidence_identifies_the_fixed_trial(self):
        self.assertEqual(self.summary['context']['valid_trials'], 60)
        facts = self.summary['facts']
        self.assertEqual(facts['pressure.trace.low_tail']['value'], 12.496044)
        self.assertEqual(facts['pressure.trace.preempt_seq']['value'], 40)
        self.assertEqual(facts['pressure.trace.rerun_seq']['value'], 41)

    def test_modified_input_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ('artifact-sha256.json', 'config.json'):
                shutil.copy2(INPUT / name, root / name)
            with (root / 'config.json').open('a') as stream:
                stream.write('\n')
            with self.assertRaisesRegex(ValueError, 'hash mismatch: config.json'):
                RUNNER.build_summary(root)

    def test_evaluation_rejects_invented_missing_duplicate_and_unshown_citations(self):
        answer = self.answer_fixture()
        self.assertTrue(RUNNER.evaluate(answer, self.summary)['passed'])
        for issue in ('invented', 'missing', 'duplicate', 'unshown'):
            with self.subTest(issue=issue):
                answer = self.answer_fixture()
                citations = answer['answers'][0]['citations']
                if issue == 'invented':
                    citations[0]['value'] = -123
                elif issue == 'missing':
                    citations.pop()
                elif issue == 'duplicate':
                    citations.append(citations[0])
                else:
                    key = 'equal.RR.wait.stdev'
                    citations.append({'fact_id': key, 'value': self.summary['facts'][key]['value']})
                self.assertFalse(RUNNER.evaluate(answer, self.summary)['passed'])

    def test_offline_and_unavailable_service_preserve_reports(self):
        with tempfile.TemporaryDirectory() as temp:
            for use_model in (False, True):
                out = Path(temp) / str(use_model)
                argv = ['run.py', '--output-root', str(out)]
                if use_model:
                    argv += ['--model', 'deepseek-r1:70b']
                with patch.object(sys, 'argv', argv), patch.object(
                        RUNNER, 'api', side_effect=URLError('offline')) as api:
                    self.assertEqual(RUNNER.main(), int(use_model))
                    self.assertEqual(api.call_count, int(use_model))
                run, = out.iterdir()
                status = json.loads((run / 'status.json').read_text())
                self.assertEqual(status['status'], 'failed' if use_model else 'prepared')
                self.assertTrue((run / 'offline.md').is_file())
                self.assertTrue((run / 'prompt.txt').is_file())


if __name__ == '__main__':
    unittest.main()
