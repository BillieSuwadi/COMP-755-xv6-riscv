"""Recalculate Phase7 outputs from preserved source manifests and guest logs."""
from collections import Counter, defaultdict
from itertools import permutations
from pathlib import Path
from types import SimpleNamespace
import csv
import importlib.util
import math
import statistics
import sys
import tarfile
import tempfile

repo, root = (Path(x).resolve() for x in sys.argv[1:])
spec = importlib.util.spec_from_file_location('phase7_audit', repo/'phase/phase7/scripts/run.py')
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)
r = entry.runner
policies = ('RR', 'PRIORITY', 'AGING')

def table(path):
    with path.open(newline='') as source:
        return list(csv.DictReader(source))

def equivalent(a, b):
    return math.isclose(float(a), float(b), rel_tol=1e-12, abs_tol=1e-9)

def check_stats(rows, keys, metric_rows, metric_key='metric'):
    published = [(tuple(row[k] for k in keys), row[metric_key]) for row in rows]
    assert len(published) == len(set(published)) and set(published) == set(metric_rows)
    for row in rows:
        key = tuple(row[k] for k in keys)
        values = metric_rows[key, row[metric_key]]
        present = [float(x) for x in values if x not in ('', None)]
        assert len(values) == 6 and int(row['n']) == len(present)
        assert int(row['missing']) == len(values) - len(present)
        expected = dict(mean=statistics.mean(present), median=statistics.median(present),
                        min=min(present), max=max(present)) if present else {}
        if len(present) > 1:
            expected['stdev'] = statistics.stdev(present)
        for field in ('mean', 'median', 'min', 'max', 'stdev'):
            match = equivalent(row[field], expected[field]) if field in expected else row[field] == ''
            assert match, (key, row[metric_key], field)

metadata = r.read_json(root/'metadata.json')
assert metadata['status'] == 'passed' and metadata['formal'] is True
assert metadata['valid_trials'] == 90 and metadata['failed_trials'] == metadata['not_started_trials'] == 0
assert metadata['source_unchanged_after_measurement']
assert metadata['upstream_usertests'] == dict.fromkeys(policies, 'passed')
config = r.read_json(root/'config.json')
cases = {c['name']: c for c in config['cases']}
attempts = table(root/'attempts.csv')
assert len(attempts) == 90 and all(a['status'] == 'valid' for a in attempts)
assert all(a['finished_utc'] <= b['started_utc'] for a,b in zip(attempts, attempts[1:]))
order = r.read_json(root/'order.json')
blocks = defaultdict(list)
kinds = ('order_index','pair_id','case','repetition','policy','first_policy')
for i in range(0, len(attempts), 3):
    group = attempts[i:i+3]
    assert len({a['pair_id'] for a in group}) == 1
    blocks[group[0]['case']].append(tuple(a['policy'] for a in group))
    for j, a in enumerate(group):
        assert all(a[key] == str(order[i+j][key]) for key in kinds)
assert all(Counter(v) == Counter(permutations(policies)) for v in blocks.values())

bundle = r.read_json(root/'source-bundle.json')
assert r.sha(root/'tested-source.tar.gz') == bundle['archive_sha256']
with tarfile.open(root/'tested-source.tar.gz') as tar:
    import hashlib
    for name, digest in bundle['files'].items():
        assert hashlib.sha256(tar.extractfile(name).read()).hexdigest() == digest
for name, digest in metadata['source_sha256'].items():
    assert bundle['files'][name] == r.sha(repo/name) == digest
for policy in policies:
    test_lines = (root/policy/'usertests.log').read_text().splitlines()
    assert len([line for line in test_lines if line.startswith('test ')]) == 75
    assert 'ALL TESTS PASSED' in test_lines
    assert f'SCHEDTEST_OK policy={policy}' in (root/policy/'api-tests.log').read_text()
    assert 'TRACETEST_OK' in (root/policy/'api-tests.log.trace').read_text()
assert len(set(metadata['pristine_fs_sha256'].values())) == 1

counts = Counter()
host_load = []
rule_totals = {p: Counter() for p in policies}
pressure_examples = []
comparison = {row['order_index']: row for row in table(root/'comparison.csv')}
process_rows = {(row['order_index'], int(row['pid'])): row for row in table(root/'process_metrics.csv')}
with tempfile.TemporaryDirectory(prefix='xv6-phase7-audit-') as tmp:
    tmp = Path(tmp)
    for a in attempts:
        path = root/a['artifact_dir']
        out = tmp/a['artifact_dir']
        out.mkdir(parents=True)
        policy = a['policy']
        data = r.validate_output((path/'output.log').read_text(), cases[a['case']], policy, out, config)
        for name in ('trace.csv','trace-meta.json','validation.json','priorities.json','rules.json','workers.json'):
            assert r.sha(path/name) == r.sha(out/name), (path, name)
        result, workers, worker_metrics, wake = r.analyze_trial(a, data, out, config)
        assert r.sha(path/'metrics.json') == r.sha(out/'metrics.json')
        assert r.sha(path/'wake-delays.json') == r.sha(out/'wake-delays.json')
        for p in result['processes']:
            for unit in ('time','ticks'):
                assert p[f'turnaround_{unit}'] == sum(p[f'{k}_{unit}']
                    for k in ('setup','waiting','runtime','sleeping'))
            row = process_rows[a['order_index'], p['pid']]
            for field in ('turnaround_time','max_ready_wait_time','runtime_time','waiting_time'):
                assert equivalent(row[field], p[field])
        for field, value in result['summary'].items():
            if type(value) in (float,int):
                assert equivalent(comparison[a['order_index']][field], value)
        trial = r.read_json(path/'trial.json')
        assert trial['analysis_status'] == 'passed'
        assert trial['kernel_sha256'] == metadata['kernel_sha256'][policy]
        assert trial['initial_fs_sha256'] == metadata['pristine_fs_sha256'][policy]
        host = table(path/'host-samples.csv')
        assert len(host) == trial['host_sample_count']
        assert all(row['external_qemu_count'] == '0' for row in host)
        host_load.extend(float(row['load1']) for row in host)
        console = (path/'console.log').read_text()
        assert '-smp 1 ' in console and 'riscv64-unknown-elf-gcc ' not in console
        if a['case'] == 'pressure' and policy == 'AGING':
            pressure_examples.append(dict(trial=a['artifact_dir'], **data['rules']))
        counts.update(traces=1, events=len(data['rows']), workers=len(workers),
                      targets=len(result['processes']), wakes=len(wake), host_samples=len(host),
                      host_monitor_errors=len(trial['monitor_errors']))
        rule_totals[policy].update({key: value for key, value in data['rules'].items()
                                    if key != 'max_age_reduction'})
        rule_totals[policy]['max_age_reduction'] = max(
            rule_totals[policy]['max_age_reduction'], data['rules']['max_age_reduction'])
assert counts['traces'] == 90 and counts['workers'] == 270 and counts['targets'] == 360

def values_by_group(rows, keys, metrics):
    result = defaultdict(list)
    for row in rows:
        for metric in metrics:
            result[tuple(row[k] for k in keys), metric].append(row[metric])
    return result

keys = ('case','policy')
check_stats(table(root/'statistics.csv'), keys, values_by_group(comparison.values(),keys,r.METRICS))
priority_runs = table(root/'priority_runs.csv')
priority_stats = table(root/'priority_statistics.csv')
keys = ('case','policy','assigned_priority','workload_role')
check_stats(priority_stats, keys, values_by_group(priority_runs, keys,{row['metric'] for row in priority_stats}))

def verify_pairs(rows, source, summary):
    keys = ('case','repetition') + (('assigned_priority','workload_role') if 'assigned_priority' in rows[0] else ())
    lookup = {(tuple(row[k] for k in keys),row['policy']):row for row in source}
    for row in rows:
        treatment, baseline = row['direction'].split('-')
        key = tuple(row[k] for k in keys)
        a = lookup[key,baseline][row['metric']]
        b = lookup[key,treatment][row['metric']]
        if a == '' or b == '':
            assert row['delta'] == ''
        else:
            assert equivalent(row['delta'], float(b)-float(a))
    stat_keys = tuple(k for k in keys if k != 'repetition') + ('direction',)
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[k] for k in stat_keys), row['metric']].append(row['delta'])
    check_stats(summary, stat_keys, groups)

verify_pairs(table(root/'paired_differences.csv'), comparison.values(),
             table(root/'paired_statistics.csv'))
verify_pairs(table(root/'priority_paired_differences.csv'), priority_runs,
             table(root/'priority_paired_statistics.csv'))
assert len(list(root.glob('*-timeline.png'))) == 15
assert len(list(root.glob('*-distribution.png'))) == 4
audit = dict(status='passed', counts=dict(counts), dropped=0, blocks=30,
             policy_order='all six permutations per case',
             load1_range=[min(host_load), max(host_load)], external_rv64_qemu_samples=0,
             rule_totals={p:dict(v) for p,v in rule_totals.items()},
             pressure_aging_runs=pressure_examples,
             checked='native and source archive hashes, 90 raw transcripts and trace pairs, every process interval partition, checked group/paired statistics, initial disk hashes, QEMU host samples, upstream logs')
r.save_json(root/'audit.json',audit)
print(audit)
