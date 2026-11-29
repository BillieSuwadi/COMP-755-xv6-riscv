"""Revalidate the captured Phase7 matrix and rebuild reports without QEMU."""
import csv
import importlib.util
import os
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace

repo, capture, output = (Path(arg).resolve() for arg in sys.argv[1:])
spec = importlib.util.spec_from_file_location('phase7_replay', repo/'phase/phase7/scripts/run.py')
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)
runner = entry.runner
policies = ('RR', 'PRIORITY', 'AGING')
meta = runner.read_json(capture/'metadata.json')
config = runner.read_json(capture/'config.json')
if meta['status'] != 'passed' or meta['phase'] != 7 or meta['valid_trials'] != 90:
    raise ValueError('Expected a complete formal Phase7 capture')
for name, digest in meta['source_sha256'].items():
    if runner.sha(repo/name) != digest:
        raise ValueError(f'The current native source differs from capture: {name}')
with (capture/'attempts.csv').open(newline='') as source:
    attempts = list(csv.DictReader(source))
if len(attempts) != 90 or any(row['status'] != 'valid' for row in attempts):
    raise ValueError('Capture ledger contains incomplete trials')
if output.exists():
    raise ValueError(f'Output already exists: {output}')
shutil.copytree(capture, output, ignore=shutil.ignore_patterns('mpl-cache'))
provenance = {
    'capture': capture.name,
    'capture_metadata_sha256': runner.sha(capture/'metadata.json'),
    'analysis_source_sha256': {
        name: runner.sha(repo/name) for name in (
            'phase/phase5/scripts/run.py', 'phase/phase7/scripts/run.py',
            'tools/scheduler_rules.py', 'tools/experiment_stats.py',
            'tools/metrics.py', 'tools/trace_format.py', 'tools/experiment_plots.py')
    },
    'replay_script_sha256': runner.sha(Path(__file__)),
    'changes': ['Check rotation across tied best candidates under AGING',
                'Summarize each priority delta metric separately',
                'Treat observed pressure outcomes as results'],
}
cases = {case['name']:case for case in config['cases']}
records = []
for row in attempts:
    label = {k: int(row[k]) if k in ('order_index','repetition') else row[k]
             for k in ('order_index','pair_id','case','repetition','policy','first_policy')}
    trial = output/row['artifact_dir']
    data = runner.validate_output((trial/'output.log').read_text(), cases[row['case']],
                                  row['policy'], trial, config)
    records.append((label, data, trial))
os.environ.setdefault('MPLCONFIGDIR', str(output/'mpl-cache'))
analysis = SimpleNamespace(path=output, meta={}, save=lambda: None)
runner.analyze_all(analysis, records, config, policies)
provenance.update(analysis.meta)
runner.save_json(output/'post-capture-analysis.json', provenance)
print(f'Revalidated and analyzed {len(records)} captured trials into {output}')
