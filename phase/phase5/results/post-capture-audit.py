"""Post-capture audit: python3 audit-phase5.py REPOSITORY RUN_DIRECTORY."""
import csv,hashlib,importlib.util,json,math,statistics,sys,tarfile
from collections import Counter,defaultdict
from pathlib import Path
repo=Path(sys.argv[1]).resolve();root=Path(sys.argv[2]).resolve()
sys.path.insert(0,str(repo/'tools'))
from trace_format import parse_export,validate_trace,validate_targets
from trace_dataset import load_trace_pair
from metrics import analyze_trace
from scheduler_rules import check_decisions,validate_worker_priorities
from experiment_stats import wake_delays,make_order,METRICS
spec=importlib.util.spec_from_file_location('audit_runner',repo/'phase/phase5/scripts/run.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def read(path):return json.loads(path.read_text())
def table(name):
    with (root/name).open(newline='') as f:return list(csv.DictReader(f))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def json_equal(a,b):return json.loads(json.dumps(a))==json.loads(json.dumps(b))
meta=read(root/'metadata.json');config=read(root/'config.json')
assert meta['status']=='passed' and meta['formal'] and meta['valid_trials']==60
assert meta['failed_trials']==meta['not_started_trials']==0
assert meta['source_unchanged_after_measurement'] and meta['phase4_native_match']
assert meta['source_sha256']==read(repo/'phase/phase4/results/metadata.json')['source_sha256']
for path,digest in meta['source_sha256'].items():assert sha(repo/path)==digest,path
bundle=read(root/'source-bundle.json')
assert sha(root/'tested-source.tar.gz')==bundle['archive_sha256']
with tarfile.open(root/'tested-source.tar.gz') as tar:
    for name,digest in bundle['files'].items():
        assert hashlib.sha256(tar.extractfile(name).read()).hexdigest()==digest,name
attempts=table('attempts.csv');order=read(root/'order.json')
assert order==make_order(config['cases'],6,config['seed']) and len(attempts)==60
assert all(a['status']=='valid' for a in attempts)
for i,a in enumerate(attempts):
    assert all(str(a[k])==str(v) for k,v in order[i].items())
    if i:assert a['started_utc']>=attempts[i-1]['finished_utc']
first={c['name']:Counter(x['policy'] for x in order[::2] if x['case']==c['name']) for c in config['cases']}
assert all(x==Counter(RR=3,PRIORITY=3) for x in first.values())
cases={c['name']:c for c in config['cases']};counts=Counter();sample_load=[];sample_busy=[];monitor_errors=[]
worker_rows={};pair_rows={};max_dropped=0;total_checks=0;priority_checks=0;total_ties=0
comparison=table('comparison.csv')
for a,summary in zip(attempts,comparison):
    out=root/a['artifact_dir'];case=cases[a['case']];policy=a['policy']
    assert summary['order_index']==a['order_index']
    raw=parse_export((out/'output.log').read_text());cached=load_trace_pair(out/'trace.csv',out/'trace-meta.json')
    assert json_equal(raw,cached)
    tm,rows,end=raw;validation=validate_trace(*raw)
    _,workers=m.p4.p1.parse_output((out/'output.log').read_text(),case)
    assert json_equal(workers,read(out/'workers.json'))
    validate_targets(rows,validation,[int(w[0]) for w in workers])
    assert json_equal(validation,read(out/'validation.json'))
    indices={int(w[0]):int(w[4]) for w in workers};priorities={int(w[0]):int(w[5]) for w in workers}
    assert json_equal(validate_worker_priorities(rows,priorities),read(out/'priorities.json'))
    rules=check_decisions(rows,policy,indices if case['name']=='equal' else None)
    assert json_equal(rules,read(out/'rules.json'))
    total_checks+=rules['priority_checks'];total_ties+=rules['tie_rotation_checks']
    if policy=='PRIORITY':priority_checks+=rules['priority_checks']
    result=analyze_trace(*raw,worker_pids=list(indices),ready_wait_threshold=config['ready_wait_threshold_time'])
    assert json_equal(result,read(out/'metrics.json'))
    wakes=wake_delays(rows,list(indices));assert json_equal(wakes,read(out/'wake-delays.json'))
    for key,value in result['summary'].items():
        expected=json.dumps(value) if isinstance(value,(dict,list)) else '' if value is None else str(value)
        assert summary[key]==expected,(a['artifact_dir'],key)
    for p in result['processes']:
        assert p['turnaround_time']==sum(p[k+'_time'] for k in ('setup','waiting','runtime','sleeping'))
        assert p['turnaround_ticks']==sum(p[k+'_ticks'] for k in ('setup','waiting','runtime','sleeping'))
    trial=read(out/'trial.json')
    assert trial['status']=='valid' and trial['analysis_status']=='passed'
    assert trial['initial_fs_sha256']==meta['pristine_fs_sha256'][policy]
    assert trial['kernel_sha256']==meta['kernel_sha256'][policy]
    monitor_errors.extend(trial['monitor_errors'])
    with (out/'host-samples.csv').open(newline='') as f:
        samples=list(csv.DictReader(f))
    assert len(samples)==trial['host_sample_count'] and all(int(s['external_qemu_count'])==0 for s in samples)
    sample_load.extend(float(s['load1']) for s in samples)
    sample_busy.extend(float(s['cpu_busy_fraction']) for s in samples if s['cpu_busy_fraction'])
    assert 'riscv64-unknown-elf-gcc' not in (out/'console.log').read_text()
    counts.update(traces=1,events=len(rows),workers=len(workers),targets=len(result['processes']),wakes=len(wakes))
    max_dropped=max(max_dropped,tm['dropped']);assert tm['policy']==policy
    worker_rows[a['case'],a['repetition'],policy]=result
    pair_rows[a['case'],a['repetition'],policy]=summary
assert len(comparison)==60 and counts['workers']==180 and counts['targets']==240 and max_dropped==0
# Independently recalculate the description columns from the saved per-run table.
groups=defaultdict(list)
for row in comparison:groups[row['case'],row['policy']].append(row)
for s in table('statistics.csv'):
    values=[float(row[s['metric']]) for row in groups[s['case'],s['policy']]] if s['metric'] in METRICS else []
    assert len(values)==int(s['n'])==6 and int(s['missing'])==0
    expected=dict(mean=statistics.mean(values),median=statistics.median(values),stdev=statistics.stdev(values),min=min(values),max=max(values))
    for k,value in expected.items():assert math.isclose(float(s[k]),value,rel_tol=1e-12,abs_tol=1e-9),(s,k)
for p in table('paired_differences.csv'):
    a=pair_rows[p['case'],p['repetition'],'RR'];b=pair_rows[p['case'],p['repetition'],'PRIORITY'];key=p['metric']
    assert math.isclose(float(p['delta']),float(b[key])-float(a[key]),rel_tol=1e-12,abs_tol=1e-9)
assert len(table('process_metrics.csv'))==240
assert all(int(s['n'])==6 for s in table('priority_statistics.csv'))
assert len(list(root.glob('*-timeline.png')))==10 and len(list(root.glob('*-distribution.png')))==4
assert not monitor_errors
report=dict(status='passed',counts=dict(counts),dropped=max_dropped,
            paired_runs=30,first_policy_counts=first,dispatch_candidate_checks=total_checks,priority_decision_checks=priority_checks,
            rr_decision_checks=total_checks-priority_checks,tie_rotation_checks=total_ties,
            native_and_archive_hashes='matched',all_60_raw_exports_csv_metrics_identities_rules='matched',
            independent_run_statistics='mean/median/sample stdev/min/max independently recomputed; n=6',
            monitor_samples=len(sample_load),external_rv64_qemu_samples=0,monitor_errors=monitor_errors,
            host_load1_min=min(sample_load),host_load1_max=max(sample_load),host_load1_mean=statistics.mean(sample_load),
            host_cpu_busy_min=min(sample_busy),host_cpu_busy_max=max(sample_busy),
            audit_script_sha256=sha(Path(__file__)),note='CPU/load are best effort descriptive observations, not evidence of an idle physical host')
(root/'audit.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
print(json.dumps(report,indent=2,ensure_ascii=False))
