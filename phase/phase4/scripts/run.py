#!/usr/bin/env python3
"""Same-source RR/Priority rule validation and controlled workload comparisons."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'tools'))
from xv6_runner import Run,Qemu,snapshot
from trace_format import parse_export,validate_trace,validate_targets,write_csv
from metrics import analyze_trace
from scheduler_rules import check_decisions,validate_worker_priorities
from visualize import plot_timeline

def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result)
    return result

p1=module('phase1_runner',ROOT/'phase/phase1/scripts/run.py')
p3=module('phase3_runner',ROOT/'phase/phase3/scripts/run.py')


def api(source,run,policy,log):
    with Qemu(source,run,1,policy=policy) as vm:
        vm.read_until_prompt(30)
        output=vm.command('schedtest',30)
        (run.path/log).write_text(output)
        if f'SCHEDTEST_OK policy={policy}' not in output or 'SCHEDTEST_FAIL' in output:
            raise RuntimeError(f'{policy} scheduler API tests failed')
        output=vm.command('tracetest',60)
        (run.path/(log+'.trace')).write_text(output)
        if 'TRACETEST_OK' not in output or 'TRACETEST_FAIL' in output:
            raise RuntimeError(f'{policy} trace API tests failed')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,default=ROOT/'phase/phase4/configs/suite.json')
    parser.add_argument('--output-root',type=Path,default=ROOT/'phase/phase4/runs')
    parser.add_argument('--upstream-tests',action='store_true')
    args=parser.parse_args();run=None
    try:
        config=p1.load_config(args.config)
        if (type(config.get('capacity')) is not int or not 1<=config['capacity']<=8192 or
                type(config.get('ready_wait_threshold_time')) is not int or config['ready_wait_threshold_time']<1 or
                any('priorities' not in c for c in config['cases'])):
            raise ValueError('Need capacity, positive time threshold and explicit priorities')
        run=Run(args.output_root.resolve(),4,config);run.check_tools()
        p3.save_json(run.path/'config.json',config)
        run.meta.update(api_tests={},validated_traces=0,regressions={})
        comparison=[];processes=[]
        with tempfile.TemporaryDirectory(prefix='xv6-phase4-') as tmp:
            frozen=Path(tmp)/'source';frozen.mkdir();snapshot(frozen,run)
            for policy in ('RR','PRIORITY'):
                source=Path(tmp)/policy;shutil.copytree(frozen,source)
                out=run.path/policy;out.mkdir()
                run.command(['make',f'SCHED_POLICY={policy}','kernel/kernel','fs.img'],source,policy+'/build.log')
                api(source,run,policy,policy+'/api-tests.log');run.meta['api_tests'][policy]='passed'
                # Verify a real flag switch on the same objects, then switch back.
                if policy=='RR':
                    for switched in ('PRIORITY','RR'):
                        run.command(['make',f'SCHED_POLICY={switched}','kernel/kernel'],source,
                                    f'RR/switch-{switched}.log')
                        with Qemu(source,run,1,policy=switched) as vm:
                            vm.read_until_prompt(30)
                            output=vm.command('schedtest')
                            (out/f'switch-{switched}-api.log').write_text(output)
                            if f'SCHEDTEST_OK policy={switched}' not in output:
                                raise RuntimeError('Build flag switch did not change kernel policy')
                    run.meta['build_switch_test']='passed RR->PRIORITY->RR'
                for case in config['cases']:
                    for repeat in range(1,config['repetitions']+1):
                        name=f"{case['name']}-{repeat}"
                        with Qemu(source,run,1,policy=policy) as vm:
                            vm.read_until_prompt(30)
                            output=vm.command(f"tracebench {config['capacity']} "+p1.benchmark_command(case),180)
                        (out/(name+'.log')).write_text(output)
                        meta,rows,end=parse_export(output)
                        p3.save_json(out/(name+'-meta.json'),dict(meta=meta,end=end));write_csv(out/(name+'.csv'),rows)
                        if meta['policy']!=policy or meta['version']!=2:
                            raise RuntimeError('Wrong running policy/schema')
                        validation=validate_trace(meta,rows,end)
                        _,workers=p1.parse_output(output,case)
                        validate_targets(rows,validation,[int(w[0]) for w in workers])
                        indices={int(w[0]):int(w[4]) for w in workers}
                        priorities={int(w[0]):int(w[5]) for w in workers}
                        assignments=validate_worker_priorities(rows,priorities)
                        rules=check_decisions(rows,policy,indices if case['name']=='equal' else None)
                        p3.save_json(out/(name+'-priorities.json'),assignments)
                        if case['name']=='equal' and rules['tie_rotation_checks']<3:
                            raise RuntimeError('Insufficient equal-priority rotation evidence')
                        if case['name']=='cpu':
                            if policy=='RR' and rules['ignored_priority_choices']<1:
                                raise RuntimeError('Missing RR priority-ignored evidence')
                            if policy=='PRIORITY':
                                exits=[r['pid'] for r in rows if r['event']=='EXIT' and r['pid'] in indices]
                                if [priorities[p] for p in exits] != sorted(case['priorities']):
                                    raise RuntimeError('Unequal CPU priorities did not finish in priority order')
                        result=analyze_trace(meta,rows,end,worker_pids=list(indices),
                                             ready_wait_threshold=config['ready_wait_threshold_time'])
                        if case['name']=='pressure' and policy=='PRIORITY':
                            low=[p for p in result['processes'] if p['role']=='worker' and priorities[p['pid']]==31]
                            if not low or not low[0]['long_ready_wait'] or rules['same_pid_reschedules']<1:
                                raise RuntimeError('Missing bounded starvation-risk/timer evidence')
                        p3.save_json(out/(name+'-validation.json'),validation)
                        p3.save_json(out/(name+'-rules.json'),rules)
                        p3.save_json(out/(name+'-metrics.json'),result)
                        label=dict(policy=policy,case=case['name'],repetition=repeat)
                        comparison.append(dict(**label,**result['summary'],**rules))
                        for p in result['processes']:
                            processes.append(dict(**label,assigned_priority=priorities.get(p['pid'],16),**p))
                        if repeat==1:
                            os.environ.setdefault('MPLCONFIGDIR',str(run.path/'mpl-cache'))
                            plot_timeline(result['intervals'],result['processes'],out/(name+'-timeline'),
                                          meta['start_time'],f"{policy} / {case['name']} / CPUS=1")
                        run.meta['validated_traces']+=1;run.save()
                        print(f'{policy}/{name}: passed, {len(rows)} events, dropped=0',flush=True)
                if args.upstream_tests:
                    # The upstream driver resets fs.img itself. Keep this log per policy.
                    run.upstream(source,'usertests',1,policy=policy)
                    shutil.move(run.path/'usertests.log',out/'usertests.log')
                    run.meta['commands'][-1]['log']=policy+'/usertests.log'
                    run.meta['regressions'][policy]='passed'
                    if policy=='PRIORITY':
                        with Qemu(source,run,1,policy=policy) as vm:
                            vm.read_until_prompt(30)
                            output=vm.command('tracebench 8192 usertests',900)
                        (out/'usertests-enabled.log').write_text(output)
                        meta,rows,end=parse_export(output)
                        if ('ALL TESTS PASSED' not in output or end['child_status']!=0 or
                                meta['policy']!='PRIORITY' or meta['count']!=len(rows)):
                            raise RuntimeError('Priority enabled-tracing usertests failed')
                        run.meta['priority_enabled_regression']=dict(status='passed',dropped=meta['dropped'],usable_for_metrics=False)
            p3.save_csv(run.path/'comparison.csv',comparison)
            p3.save_csv(run.path/'process_metrics.csv',processes)
        run.finish();return 0
    except (Exception,KeyboardInterrupt) as error:
        if run:run.finish(error)
        print(f'FAILED: {error}',file=sys.stderr);return 1


if __name__=='__main__':sys.exit(main())
