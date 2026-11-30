"""Literal statistics, ordering, wake pairing and serial pipeline contracts."""
import csv
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import importlib.util
from types import SimpleNamespace
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))


class ExperimentStatsTests(unittest.TestCase):
    def test_sample_statistics_and_missing_values(self):
        from experiment_stats import describe
        d=describe([1,2,3,4,5,None])
        self.assertEqual((d['n'],d['missing'],d['mean'],d['median'],d['min'],d['max']),(5,1,3,3,1,5))
        self.assertAlmostEqual(d['stdev'],1.5811388300841898)
        self.assertIsNone(describe([7])['stdev'])
        self.assertIsNone(describe([None])['mean'])

    def test_nonfinite_statistics_rejected(self):
        from experiment_stats import describe
        for bad in (float('nan'),float('inf'),True):
            with self.assertRaises(ValueError):describe([1,bad])

    def test_seeded_adjacent_pairs_and_balanced_first_policy(self):
        from experiment_stats import make_order
        cases=[{'name':'cpu'},{'name':'sleep'}]
        order=make_order(cases,6,42)
        self.assertEqual(order,make_order(cases,6,42))
        self.assertEqual(len(order),24)
        for i in range(0,len(order),2):
            a,b=order[i:i+2]
            self.assertEqual((a['case'],a['repetition']),(b['case'],b['repetition']))
            self.assertEqual({a['policy'],b['policy']},{'RR','PRIORITY'})
        for name in ('cpu','sleep'):
            first=[r['policy'] for r in order[::2] if r['case']==name]
            self.assertEqual(first.count('RR'),3)
            self.assertEqual(first.count('PRIORITY'),3)

    def test_pairing_uses_matching_case_and_repetition(self):
        from experiment_stats import paired_differences
        rows=[dict(case='cpu',repetition=1,policy='RR',value=10),
              dict(case='cpu',repetition=2,policy='PRIORITY',value=25),
              dict(case='cpu',repetition=1,policy='PRIORITY',value=8),
              dict(case='cpu',repetition=2,policy='RR',value=20)]
        result=paired_differences(rows,['value'])
        self.assertEqual([r['delta'] for r in result],[-2,5])
        with self.assertRaises(ValueError):paired_differences(rows[:-1],['value'])

    def test_wake_to_run_pair_is_not_startup_response(self):
        from test_phase3 import fixture,COMPLEX
        from experiment_stats import wake_delays
        _,rows,_=fixture(COMPLEX)
        result=wake_delays(rows,[2])
        self.assertEqual(len(result),1)
        self.assertEqual((result[0]['wake_time'],result[0]['run_time'],result[0]['delay_time']),(20,22,2))


def runner():
    spec=importlib.util.spec_from_file_location('phase5_test_runner',ROOT/'phase/phase5/scripts/run.py')
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result)
    return result


class FailurePreservationTests(unittest.TestCase):
    def test_workspace_lock_excludes_second_run_and_releases(self):
        from host_observer import WorkspaceLock
        with tempfile.TemporaryDirectory() as tmp:
            with WorkspaceLock(tmp):
                with self.assertRaisesRegex(RuntimeError,'workspace lock'):
                    with WorkspaceLock(tmp):pass
            with WorkspaceLock(tmp):pass

    def test_failed_trial_is_not_retried_and_other_planned_trial_is_kept(self):
        module=runner()
        with tempfile.TemporaryDirectory() as tmp:
            run=SimpleNamespace(path=Path(tmp),meta={},save=lambda:None)
            attempts=[dict(order_index=i+1,pair_id='probe-1',case='probe',repetition=1,
                           policy=p,first_policy='RR',status='not_started',started_utc='',
                           finished_utc='',error='',artifact_dir=f'trials/{p}')
                      for i,p in enumerate(('RR','PRIORITY'))]
            with patch.object(module,'collect',side_effect=[TimeoutError('test timeout'),{'valid':True}]) as capture:
                records=module.collect_trials(run,attempts,{'RR':None,'PRIORITY':None},
                                             {'RR':None,'PRIORITY':None},{'RR':'a','PRIORITY':'b'},
                                             dict(cases=[{'name':'probe'}],cooldown_seconds=0))
            self.assertEqual(capture.call_count,2)
            self.assertEqual([a['status'] for a in attempts],['failed','valid'])
            self.assertIn('test timeout',attempts[0]['error'])
            self.assertEqual((len(records),run.meta['failed_trials'],run.meta['valid_trials']),(1,1,1))
            self.assertEqual(len(list(csv.DictReader((run.path/'attempts.csv').read_text().splitlines()))),2)

    def test_plot_failure_publishes_no_aggregate(self):
        from test_phase3 import fixture,COMPLEX
        module=runner();meta,rows,end=fixture(COMPLEX)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);trial=root/'trial';trial.mkdir()
            run=SimpleNamespace(path=root,meta={})
            data=dict(meta=meta,rows=rows,end=end,workers=[('2','cpu','2','1','0','16')],rules={})
            labels=[dict(case='probe',repetition=1,policy=p) for p in ('RR','PRIORITY')]
            with patch.object(module,'plot_timeline'),patch.object(module,'plot_distributions',side_effect=RuntimeError('plot failed')):
                with self.assertRaisesRegex(RuntimeError,'plot failed'):
                    module.analyze_all(run,[(label,data,trial) for label in labels],
                                       dict(ready_wait_threshold_time=2,cases=[{'name':'probe'}]))
            for name in ('comparison.csv','statistics.csv','paired_differences.csv','priority_statistics.csv'):
                self.assertFalse((root/name).exists())

    def test_external_qemu_observation_is_retained(self):
        from host_observer import HostMonitor
        with patch('host_observer.visible_qemus',return_value=[dict(pid=999,process_group=999)]):
            with HostMonitor(100,.1) as monitor:pass
        self.assertTrue(all(r['external_qemu_pids']==[999] for r in monitor.rows))


class ReviewRegressionTests(unittest.TestCase):
    def invoke(self,module,tmp,extra=()):
        config=Path(tmp)/'config.json';config.write_text(json.dumps(Phase5PipelineTests().config()))
        with patch.object(sys,'argv',['run.py','--smoke','--config',str(config),'--output-root',tmp,*extra]),contextlib.redirect_stderr(io.StringIO()):
            return module.main()

    def test_lock_is_held_before_any_preflight_command(self):
        module=runner()
        with tempfile.TemporaryDirectory() as tmp,patch.object(module.WorkspaceLock,'__enter__',side_effect=RuntimeError('held')),patch.object(module.Run,'check_tools'),patch.object(module.Run,'command') as command:
            self.assertEqual(self.invoke(module,tmp,['--preflight-tests']),1)
            command.assert_not_called()

    def test_tool_failure_keeps_every_planned_not_started_trial(self):
        module=runner()
        with tempfile.TemporaryDirectory() as tmp,patch.object(module.Run,'check_tools',side_effect=RuntimeError('missing tool')):
            self.assertEqual(self.invoke(module,tmp),1)
            root=next(Path(tmp).glob('*/metadata.json')).parent
            self.assertTrue((root/'attempts.csv').exists())
            attempts=list(csv.DictReader((root/'attempts.csv').read_text().splitlines()))
            self.assertEqual(len(attempts),4)
            self.assertTrue(all(a['status']=='not_started' for a in attempts))

    def test_changed_startup_host_code_aborts_before_commands(self):
        module=runner()
        with tempfile.TemporaryDirectory() as tmp,patch.object(module,'HOST_STARTUP_SHA256',{'tools/experiment_stats.py':'0'*64},create=True),patch.object(module.Run,'check_tools'),patch.object(module.Run,'command') as command:
            self.assertEqual(self.invoke(module,tmp),1)
            command.assert_not_called()
            meta=json.loads(next(Path(tmp).glob('*/metadata.json')).read_text())
            self.assertIn('startup',meta['error'])

    def test_deferred_pressure_failure_marks_trial_and_ledger_failed(self):
        from test_phase3 import fixture,COMPLEX
        module=runner();meta,rows,end=fixture(COMPLEX)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);trial=root/'trial';trial.mkdir()
            run=SimpleNamespace(path=root,meta={},save=lambda:None)
            label=dict(order_index=1,pair_id='pressure-1',case='pressure',repetition=1,policy='PRIORITY',first_policy='PRIORITY')
            module.save_csv(root/'attempts.csv',[dict(**label,status='valid',error='')])
            module.save_json(trial/'trial.json',dict(status='valid'))
            data=dict(meta=meta,rows=rows,end=end,workers=[('2','cpu','2','1','0','31')],rules={'same_pid_reschedules':0})
            with self.assertRaisesRegex(ValueError,'pressure-1.*PRIORITY'):
                module.analyze_all(run,[(label,data,trial)],dict(ready_wait_threshold_time=2000000,cases=[{'name':'pressure'}]))
            attempts=list(csv.DictReader((root/'attempts.csv').read_text().splitlines()))
            self.assertEqual(attempts[0]['status'],'failed')
            self.assertEqual(json.loads((trial/'trial.json').read_text())['status'],'failed')
            self.assertEqual(run.meta['failed_trials'],1)
            self.assertFalse((root/'statistics.csv').exists())

    def test_source_bundle_includes_preflight_fixture_dependencies(self):
        module=runner()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);frozen=root/'source';frozen.mkdir()
            manifest=module.archive_sources(SimpleNamespace(path=root),frozen)
            for path in ('phase/phase2/results/cpu-1.csv','phase/phase2/results/cpu-1-validation.json',
                         'phase/phase2/results/overflow.csv','phase/phase3/configs/suite.json'):
                self.assertIn(path,manifest)

    def test_smoke_can_borrow_only_an_inherited_locked_descriptor(self):
        from host_observer import WorkspaceLock
        with tempfile.TemporaryDirectory() as tmp:
            with WorkspaceLock(tmp) as lock:
                env=dict(os.environ,XV6_PHASE5_LOCK_FD=str(lock.file.fileno()))
                code='from host_observer import WorkspaceLock; import sys\nwith WorkspaceLock(sys.argv[1],allow_inherited=True): print("borrowed")'
                r=subprocess.run([sys.executable,'-c',code,tmp],env=dict(env,PYTHONPATH=str(ROOT/'tools')),
                                 pass_fds=(lock.file.fileno(),),capture_output=True,text=True,timeout=10)
                self.assertEqual(r.returncode,0,r.stderr)
                self.assertIn('borrowed',r.stdout)


class Phase5PipelineTests(unittest.TestCase):
    def config(self):
        return dict(cpus=1,repetitions=2,capacity=8192,seed=42,
                    ready_wait_threshold_time=2000000,cooldown_seconds=0,
                    monitor_interval_seconds=0.1,trial_timeout_seconds=60,
                    cases=[dict(name='probe',mode='cpu',workers=2,rounds=2,work=1000,
                                sleep_ticks=0,priorities=[4,28])])

    def test_formal_run_rejects_too_few_repetitions(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'config.json';p.write_text(json.dumps(self.config()))
            r=subprocess.run([sys.executable,str(ROOT/'phase/phase5/scripts/run.py'),
                              '--config',str(p),'--output-root',tmp],capture_output=True,text=True,timeout=30)
            self.assertNotEqual(r.returncode,0)
            self.assertIn('at least 5',r.stderr)

    def test_smoke_is_explicit_and_keeps_all_four_trials(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'config.json';p.write_text(json.dumps(self.config()))
            r=subprocess.run([sys.executable,str(ROOT/'phase/phase5/scripts/run.py'),
                              '--smoke','--config',str(p),'--output-root',tmp],
                              capture_output=True,text=True,timeout=180,
                              pass_fds=((int(os.environ['XV6_PHASE5_LOCK_FD']),)
                                        if 'XV6_PHASE5_LOCK_FD' in os.environ else ()),
                              env=dict(os.environ,SCHED_POLICY='PRIORITY'))
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            paths=list(Path(tmp).glob('*/metadata.json'));self.assertEqual(len(paths),1)
            run=paths[0].parent;m=json.loads(paths[0].read_text())
            self.assertFalse(m['formal'])
            self.assertEqual((m['status'],m['valid_trials'],m['failed_trials']),('passed',4,0))
            attempts=list(csv.DictReader((run/'attempts.csv').read_text().splitlines()))
            self.assertEqual(len(attempts),4)
            self.assertTrue(all(a['status']=='valid' for a in attempts))
            stats=list(csv.DictReader((run/'statistics.csv').read_text().splitlines()))
            self.assertTrue(all(int(x['n'])==2 for x in stats if x['metric']=='mean_worker_waiting_time'))
            self.assertTrue((run/'waiting-distribution.png').is_file())


if __name__=='__main__':unittest.main()
