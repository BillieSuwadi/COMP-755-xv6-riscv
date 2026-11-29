#!/usr/bin/env python3
"""Freeze Phase4 and collect balanced, serial RR/Priority repeated experiments."""
import argparse
import csv
from collections import defaultdict
import hashlib
import importlib.util
import math
import os
from pathlib import Path
import shutil
import sys
import tarfile
import tempfile
import time
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[3]
# Fingerprint before importing any project Python code. Recheck before and after
# preflight so its time window cannot silently substitute newly edited source.
HOST_STARTUP_SHA256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in sorted(list((ROOT/'tools').glob('*.py'))+
                                    list((ROOT/'phase').glob('phase*/scripts/*.py')))}
sys.path.insert(0,str(ROOT/'tools'))
from xv6_runner import Run,Qemu,snapshot
from trace_format import parse_export,validate_trace,validate_targets,write_csv
from trace_dataset import read_json
from metrics import analyze_trace
from scheduler_rules import check_decisions,validate_worker_priorities
from scheduler_rules import AGING_LEVELS_PER_TICK
from visualize import plot_timeline
from experiment_stats import (describe,make_order,paired_differences,wake_delays,
                              grouped_statistics,summarize_differences,METRICS)
from host_observer import WorkspaceLock,HostMonitor,visible_qemus,utc
from experiment_plots import plot_distributions

spec=importlib.util.spec_from_file_location('phase4_runner',ROOT/'phase/phase4/scripts/run.py')
p4=importlib.util.module_from_spec(spec);spec.loader.exec_module(p4)
save_json=p4.p3.save_json
save_csv=p4.p3.save_csv


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_startup():
    for path,digest in HOST_STARTUP_SHA256.items():
        if sha(ROOT/path)!=digest:raise ValueError(f'Host source differs from startup: {path}')


def load_config(path,smoke):
    config=read_json(path)
    p4.p1.load_config(path)
    for key,lo,hi in [('capacity',1,8192),('ready_wait_threshold_time',1,10**15),
                      ('seed',0,2**32-1),('trial_timeout_seconds',1,1800)]:
        if type(config.get(key)) is not int or not lo<=config[key]<=hi:
            raise ValueError(f'{key} must be an integer in [{lo},{hi}]')
    for key,lo,hi in [('cooldown_seconds',0,60),('monitor_interval_seconds',.05,2)]:
        v=config.get(key)
        if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:
            raise ValueError(f'{key} must be finite in [{lo},{hi}]')
    if any('priorities' not in c for c in config['cases']):
        raise ValueError('Every workload needs explicit priorities')
    if not smoke:
        if config['repetitions']<5:raise ValueError('Formal experiments need at least 5 repetitions')
        baseline=read_json(ROOT/'phase/phase4/results/config.json')
        if config['cases']!=baseline['cases'] or config['capacity']!=8192:
            raise ValueError('Formal workloads/capacity must match the frozen Phase4 suite')
    return config


def assert_no_external():
    external=visible_qemus()
    if external:raise RuntimeError(f'External visible RISC-V QEMU: {external}')


def save_attempts(run,attempts):
    save_csv(run.path/'attempts.csv',attempts)
    run.meta.update(valid_trials=sum(a['status']=='valid' for a in attempts),
                    failed_trials=sum(a['status']=='failed' for a in attempts),
                    not_started_trials=sum(a['status']=='not_started' for a in attempts))
    run.save()


def validate_output(output,case,policy,out,config):
    meta,rows,end=parse_export(output)
    save_json(out/'trace-meta.json',dict(meta=meta,end=end));write_csv(out/'trace.csv',rows)
    if meta['policy']!=policy or meta['version']!=2:
        raise ValueError('Running policy/version differs from request')
    validation=validate_trace(meta,rows,end)
    _,workers=p4.p1.parse_output(output,case)
    validate_targets(rows,validation,[int(w[0]) for w in workers])
    indices={int(w[0]):int(w[4]) for w in workers}
    priorities={int(w[0]):int(w[5]) for w in workers}
    assignments=validate_worker_priorities(rows,priorities)
    rules=check_decisions(rows,policy,indices if case['name']=='equal' else None)
    if 'aging_levels_per_tick' in config:
        for field in ('aged_dispatches','aging_overrides','max_age_reduction'):
            rules.setdefault(field,0)
    if case['name']=='equal' and policy!='AGING' and rules['tie_rotation_checks']<3:
        raise ValueError('Insufficient equal-priority rotation evidence')
    if case['name']=='cpu':
        if policy=='RR' and rules['ignored_priority_choices']<1:
            raise ValueError('Missing RR priority-ignored evidence')
        if policy=='PRIORITY':
            exits=[priorities[r['pid']] for r in rows if r['event']=='EXIT' and r['pid'] in indices]
            if exits!=sorted(case['priorities']):raise ValueError('CPU priority completion order violated')
    save_json(out/'validation.json',validation);save_json(out/'priorities.json',assignments)
    save_json(out/'rules.json',rules);save_json(out/'workers.json',workers)
    return dict(meta=meta,rows=rows,end=end,workers=workers,rules=rules)


def collect(source,golden,kernel_hash,policy,case,out,config):
    out.mkdir(parents=True)
    assert_no_external()
    shutil.copy2(golden,source/'fs.img')
    if sha(source/'fs.img')!=sha(golden):raise ValueError('Disk reset hash differs')
    if sha(source/'kernel/kernel')!=kernel_hash:raise ValueError('Kernel changed before measurement')
    record=dict(started_utc=utc(),initial_fs_sha256=sha(golden),kernel_sha256=kernel_hash,
                command=f"tracebench {config['capacity']} "+p4.p1.benchmark_command(case))
    save_json(out/'trial.json',record)
    monitor=None
    try:
        with Qemu(source,SimpleNamespace(path=out),1,policy=policy) as vm:
            monitor=HostMonitor(vm.proc.pid,config['monitor_interval_seconds'])
            with monitor:
                vm.read_until_prompt(30)
                output=vm.command(record['command'],config['trial_timeout_seconds'])
        (out/'output.log').write_text(output)
        if any(r['external_qemu_count'] for r in monitor.rows):
            raise RuntimeError('External visible QEMU overlapped this trial')
        assert_no_external()
        if sha(source/'kernel/kernel')!=kernel_hash:raise ValueError('Kernel changed during measurement')
        result=validate_output(output,case,policy,out,config)
        record['status']='valid'
        return result
    except BaseException as error:
        record.update(status='failed',error=str(error));raise
    finally:
        record['finished_utc']=utc()
        if monitor is not None:
            if monitor.rows:save_csv(out/'host-samples.csv',monitor.rows)
            record['monitor_errors']=monitor.errors
            record['host_sample_count']=len(monitor.rows)
        save_json(out/'trial.json',record)


def archive_sources(run,frozen):
    files=list(sorted(frozen.rglob('*')))
    extras=sorted(set(list((ROOT/'tools').glob('*.py'))+list((ROOT/'tests').glob('*.py'))+
                      list((ROOT/'phase').glob('phase*/scripts/*.py'))+
                      list((ROOT/'phase/phase5').glob('*.md'))+
                      list((ROOT/'phase/phase5/configs').glob('*.json'))+
                      list((ROOT/'phase/phase3/fixtures').glob('*'))+
                      list((ROOT/'phase').glob('phase*/configs/*.json'))+
                      [p for p in (ROOT/'phase/phase2/results').iterdir()
                       if p.suffix in ('.csv','.json')]))
    manifest={str(p.relative_to(frozen)):sha(p) for p in files if p.is_file()}
    manifest.update({str(p.relative_to(ROOT)):sha(p) for p in extras if p.is_file()})
    # The Phase4 comparison reference is an input, not an assumed Git revision.
    extras += [ROOT/'phase/phase4/results/config.json',ROOT/'phase/phase4/results/metadata.json']
    manifest.update({str(p.relative_to(ROOT)):sha(p) for p in extras[-2:]})
    with tarfile.open(run.path/'tested-source.tar.gz','w:gz') as tar:
        for p in files:
            if p.is_file():tar.add(p,arcname=str(p.relative_to(frozen)))
        for p in extras:
            if p.is_file():tar.add(p,arcname=str(p.relative_to(ROOT)))
    save_json(run.path/'source-bundle.json',dict(files=manifest,
              archive_sha256=sha(run.path/'tested-source.tar.gz')))
    return manifest


def collect_trials(run,attempts,sources,goldens,kernels,config):
    records=[];cases={c['name']:c for c in config['cases']}
    for attempt in attempts:
        if attempt['order_index']>1:time.sleep(config['cooldown_seconds'])
        attempt.update(status='running',started_utc=utc());save_attempts(run,attempts)
        label={k:attempt[k] for k in ('order_index','pair_id','case','repetition','policy','first_policy')}
        policy=attempt['policy'];out=run.path/attempt['artifact_dir']
        try:
            data=collect(sources[policy],goldens[policy],kernels[policy],policy,cases[attempt['case']],out,config)
            records.append((label,data,out));attempt['status']='valid'
        except Exception as error:attempt.update(status='failed',error=f'{type(error).__name__}: {error}')
        except BaseException as error:
            attempt.update(status='failed',error=f'{type(error).__name__}: {error}');raise
        finally:
            attempt['finished_utc']=utc();save_attempts(run,attempts)
        print(f"{attempt['order_index']}/{len(attempts)} {attempt['pair_id']} {policy}: {attempt['status']}",flush=True)
    return records


def analyze_trial(label,data,out,config):
    result=analyze_trace(data['meta'],data['rows'],data['end'],
                         worker_pids=[int(w[0]) for w in data['workers']],
                         ready_wait_threshold=config['ready_wait_threshold_time'])
    workers={int(w[0]):dict(worker_index=int(w[4]),assigned_priority=int(w[5]),workload_role=w[1])
             for w in data['workers']}
    worker_metrics=[p for p in result['processes'] if p['pid'] in workers]
    wake=wake_delays(data['rows'],list(workers))
    if label['case']=='pressure' and label['policy']=='PRIORITY' and 'aging_levels_per_tick' not in config:
        low=[p for p in worker_metrics if workers[p['pid']]['assigned_priority']==31]
        if not low or not low[0]['long_ready_wait'] or data['rules']['same_pid_reschedules']<1:
            raise ValueError('Missing bounded starvation-risk/timer evidence')
    save_json(out/'metrics.json',result);save_json(out/'wake-delays.json',wake)
    trial=read_json(out/'trial.json') if (out/'trial.json').exists() else {}
    trial['analysis_status']='passed';save_json(out/'trial.json',trial)
    return result,workers,worker_metrics,wake


def mark_analysis_failure(run,label,out,error):
    message=f"{label['case']}-{label['repetition']}-{label['policy']}: {type(error).__name__}: {error}"
    trial=read_json(out/'trial.json') if (out/'trial.json').exists() else {}
    trial.update(status='failed',analysis_status='failed',error=message)
    save_json(out/'trial.json',trial)
    path=run.path/'attempts.csv'
    if path.exists():
        with path.open(newline='') as stream:attempts=list(csv.DictReader(stream))
        for attempt in attempts:
            if str(attempt['order_index'])==str(label['order_index']):
                attempt.update(status='failed',error=message)
        save_attempts(run,attempts)
    return message


def analyze_all(run,records,config,policies=('RR','PRIORITY')):
    comparison=[];processes=[];wakes=[];priority_runs=[]
    analyzed=[];errors=[]
    # Finish all per-trial validation before any plotting or aggregate publication.
    for label,data,out in records:
        try:analyzed.append((label,data,out,*analyze_trial(label,data,out,config)))
        except Exception as error:errors.append(mark_analysis_failure(run,label,out,error))
    if errors:raise ValueError('Deferred trial validation failed: '+'; '.join(errors))
    # Stage every aggregate/plot before exposing any complete summary.
    with tempfile.TemporaryDirectory(prefix='.analysis-',dir=run.path) as tmp:
        stage=Path(tmp)
        for label,data,out,result,workers,worker_metrics,wake in analyzed:
            delays=describe(w['delay_time'] for w in wake)
            summary=dict(**label,**result['summary'],**data['rules'],
                         max_worker_ready_wait_time=max(p['max_ready_wait_time'] for p in worker_metrics),
                         max_worker_ready_wait_ticks=max(p['max_ready_wait_ticks'] for p in worker_metrics),
                         long_wait_worker_count=sum(p['long_ready_wait'] for p in worker_metrics),
                         worker_wake_count=len(wake),mean_worker_wake_delay_time=delays['mean'],
                         max_worker_wake_delay_time=delays['max'])
            comparison.append(summary)
            labeled=[]
            for p in result['processes']:
                identity=workers.get(p['pid'],dict(worker_index=None,assigned_priority=16,workload_role='command'))
                row=dict(**label,**identity,**p);processes.append(row)
                if p['pid'] in workers:labeled.append(row)
            for w in wake:wakes.append(dict(**label,**workers[w['pid']],**w))
            groups=defaultdict(list)
            for p in labeled:groups[p['assigned_priority'],p['workload_role']].append(p)
            for (priority,role),group in sorted(groups.items()):
                row=dict(**label,assigned_priority=priority,workload_role=role,worker_count=len(group))
                for metric in ('waiting_time','turnaround_time','response_time','runtime_time',
                               'sleeping_time','max_ready_wait_time','dispatch_count'):
                    row[metric]=describe(p[metric] for p in group)['mean']
                # Each run contributes once per priority/role group, independent of worker count.
                priority_runs.append(row)
            if label['repetition']==1:
                plot_timeline(result['intervals'],result['processes'],
                              stage/f"{label['case']}-{label['policy']}-timeline",data['meta']['start_time'],
                              f"{label['policy']} / {label['case']} / repetition 1 / CPUS=1")
        stats=grouped_statistics(comparison,['case','policy'],METRICS)
        pairs=paired_differences(comparison,METRICS,policies)
        pair_stats=summarize_differences(pairs)
        priority_metrics=['waiting_time','turnaround_time','response_time','runtime_time',
                          'sleeping_time','max_ready_wait_time','dispatch_count']
        priority_stats=grouped_statistics(priority_runs,['case','policy','assigned_priority','workload_role'],
                                          priority_metrics)
        if 'AGING' in policies:
            strata=defaultdict(list)
            for row in priority_runs:
                strata[row['assigned_priority'],row['workload_role']].append(row)
            priority_pairs=[]
            for (priority,role),rows in sorted(strata.items()):
                priority_pairs.extend(dict(assigned_priority=priority,workload_role=role,**pair)
                                      for pair in paired_differences(rows,priority_metrics,policies))
            save_csv(stage/'priority_paired_differences.csv',priority_pairs)
            save_csv(stage/'priority_paired_statistics.csv',summarize_differences(
                priority_pairs,('case','assigned_priority','workload_role')))
        for name,rows in [('comparison',comparison),('process_metrics',processes),('statistics',stats),
                          ('paired_differences',pairs),('paired_statistics',pair_stats),
                          ('priority_runs',priority_runs),('priority_statistics',priority_stats)]:
            save_csv(stage/(name+'.csv'),rows)
        if wakes:save_csv(stage/'wake_delays.csv',wakes)
        if 'AGING' in policies:
            plot_distributions(comparison,config['cases'],stage,policies)
        else:
            plot_distributions(comparison,config['cases'],stage)
        moved=[]
        try:
            for p in sorted(stage.iterdir()):
                target=run.path/p.name;p.replace(target);moved.append(target)
        except BaseException:
            for p in moved:p.unlink(missing_ok=True)
            raise
    run.meta.update(validated_traces=len(records),analyzed_targets=len(processes),
                    analyzed_workers=sum(p['role']=='worker' for p in processes),observed_wakes=len(wakes),
                    statistical_unit='one fresh QEMU run; paired by case and repetition',
                    statistics_ddof=1)


def restore_phase4_native(frozen, expected):
    """Recover the verified native baseline for Phase5 after later changes."""
    root=ROOT/'phase/phase4/results'
    archive=root/'tested-source.tar.gz'
    manifest=read_json(root/'source-bundle.json')
    if sha(archive)!=manifest['sha256'] or manifest['source_sha256']!=expected:
        raise ValueError('Phase4 source bundle identity mismatch')
    with tarfile.open(archive) as tar:
        for name,digest in expected.items():
            member=tar.getmember(name)
            if not member.isfile():
                raise ValueError(f'Unexpected source archive member: {name}')
            data=tar.extractfile(member).read()
            if hashlib.sha256(data).hexdigest()!=digest:
                raise ValueError(f'Phase4 source digest mismatch: {name}')
            path=frozen/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(data)
    for path in frozen.rglob('*'):
        if path.is_file() and str(path.relative_to(frozen)) not in expected:
            path.unlink()


def upstream_controls(run,source,policy):
    try:
        run.upstream(source,'usertests',1,policy=policy)
    finally:
        for name in ('usertests.log','usertests-detail.log'):
            if (run.path/name).exists():
                (run.path/name).replace(run.path/policy/name)
        if run.meta['commands'][-1]['log']=='usertests.log':
            run.meta['commands'][-1]['log']=f'{policy}/usertests.log'
            run.save()


def main(phase=5,policies=('RR','PRIORITY')):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,default=ROOT/'phase/phase5/configs/suite.json')
    parser.add_argument('--output-root',type=Path,default=ROOT/f'phase/phase{phase}/runs')
    parser.add_argument('--smoke',action='store_true',help='diagnostic only, never formal acceptance')
    parser.add_argument('--preflight-tests',action='store_true',help='full host tests under reservation, before capture')
    args=parser.parse_args();run=None;attempts=[]
    try:
        config=load_config(args.config,args.smoke)
        if phase==7:
            if not args.smoke and config!=read_json(ROOT/'phase/phase5/configs/suite.json'):
                raise ValueError('Phase7 formal runs use the Phase5 six-repeat configuration')
            config.update(aging_levels_per_tick=AGING_LEVELS_PER_TICK,policies=policies)
        run=Run(args.output_root.resolve(),phase,config)
        run.meta.update(formal=not args.smoke,valid_trials=0,failed_trials=0,
                        observation_scope='best effort /proc PID namespace; load is descriptive, not a filter')
        save_json(run.path/'config.json',config)
        order=make_order(config['cases'],config['repetitions'],config['seed'],policies)
        save_json(run.path/'order.json',order)
        for item in order:
            attempts.append(dict(**item,status='not_started',started_utc='',finished_utc='',error='',
                                 artifact_dir=f"trials/{item['order_index']:03}-{item['case']}-{item['repetition']}-{item['policy']}"))
        save_attempts(run,attempts)
        with WorkspaceLock(ROOT,allow_inherited=args.smoke) as lock:
            verify_startup()
            run.meta['host_startup_sha256']=HOST_STARTUP_SHA256
            run.check_tools()
            if args.preflight_tests or (phase==7 and not args.smoke):
                run.command([sys.executable,'-m','unittest','discover','-s','tests','-v'],
                            ROOT,'preflight-tests.log',timeout=600,
                            env=dict(os.environ,XV6_PHASE5_LOCK_FD=str(lock.file.fileno())),
                            pass_fds=(lock.file.fileno(),))
                run.meta['preflight_tests']='passed'
            else:run.meta['preflight_tests']='not requested (diagnostic or separately verified)'
            verify_startup()
            with tempfile.TemporaryDirectory(prefix=f'xv6-phase{phase}-') as tmp:
                assert_no_external()
                frozen=Path(tmp)/'source';frozen.mkdir();snapshot(frozen,run)
                phase4=read_json(ROOT/'phase/phase4/results/metadata.json')
                expected=phase4['source_sha256']
                historical=False
                if phase==5:
                    if run.meta['source_sha256']!=expected:
                        restore_phase4_native(frozen,expected)
                        run.meta['source_sha256']=expected
                        historical=True
                    run.meta['phase4_native_match']=True
                    run.meta['native_origin']='phase4 archive' if historical else 'working tree snapshot'
                else:
                    allowed={'Makefile','kernel/proc.c','kernel/proc.h','kernel/sched.h',
                             'user/schedtest.c','user/tracebench.c'}
                    actual=run.meta['source_sha256']
                    changed={name for name in actual.keys()|expected.keys()
                             if actual.get(name)!=expected.get(name)}
                    if set(actual)!=set(expected) or changed!=allowed:
                        raise ValueError(f'Unexpected Phase7 native differences: {sorted(changed)}')
                    macro=f'#define AGING_LEVELS_PER_TICK {AGING_LEVELS_PER_TICK}'
                    if macro not in (frozen/'kernel/sched.h').read_text().splitlines():
                        raise ValueError('Host and kernel aging step differ')
                    run.meta['phase4_native_differences']=sorted(changed)
                manifest=archive_sources(run,frozen)
                sources={};goldens={};kernels={};images={}
                for policy in policies:
                    source=Path(tmp)/policy;shutil.copytree(frozen,source);sources[policy]=source
                    (run.path/policy).mkdir()
                    run.command(['make','-j2',f'SCHED_POLICY={policy}','kernel/kernel','fs.img'],
                                source,policy+'/build.log')
                    golden=Path(tmp)/(policy+'-pristine.img');shutil.copy2(source/'fs.img',golden)
                    goldens[policy]=golden;kernels[policy]=sha(source/'kernel/kernel');images[policy]=sha(golden)
                if len(set(images.values()))!=1:raise ValueError('Policies did not start with identical disks')
                run.meta.update(kernel_sha256=kernels,pristine_fs_sha256=images)
                run.meta['upstream_usertests']={}
                for policy in policies:
                    source=sources[policy];shutil.copy2(goldens[policy],source/'fs.img')
                    p4.api(source,SimpleNamespace(path=run.path/policy),policy,'api-tests.log')
                    if phase==7 and not args.smoke:
                        upstream_controls(run,source,policy)
                        run.meta['upstream_usertests'][policy]='passed'
                        run.save()
                    collect(source,goldens[policy],kernels[policy],policy,config['cases'][0],
                            run.path/'rehearsal'/policy,config)
                run.meta['api_and_excluded_rehearsal']='passed all policies; not independent measurements'
                run.meta['measurement_started_utc']=utc();run.save()
                records=collect_trials(run,attempts,sources,goldens,kernels,config)
                run.meta['measurement_finished_utc']=utc();run.save()
                if any(a['status']!='valid' for a in attempts):
                    raise RuntimeError('Incomplete batch: see all outcomes in attempts.csv; no automatic retries')
                for path,digest in manifest.items():
                    check_root=frozen if historical and path in expected else ROOT
                    if sha(check_root/path)!=digest:raise ValueError(f'Source changed during collection: {path}')
                run.meta['source_unchanged_after_measurement']=True
                os.environ.setdefault('MPLCONFIGDIR',str(run.path/'mpl-cache'))
                if phase==5:
                    analyze_all(run,records,config)
                else:
                    analyze_all(run,records,config,policies)
        run.finish();return 0
    except (Exception,KeyboardInterrupt) as error:
        if run:run.finish(error)
        print(f'FAILED: {type(error).__name__}: {error}',file=sys.stderr);return 1


if __name__=='__main__':sys.exit(main())
