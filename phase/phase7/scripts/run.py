#!/usr/bin/env python3
"""Run the Phase5 matrix with an additional single-CPU aging policy."""
import importlib.util
from pathlib import Path
import sys

PHASE5 = Path(__file__).resolve().parents[2] / 'phase5/scripts/run.py'
SPEC = importlib.util.spec_from_file_location('phase5_experiment', PHASE5)
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)

if __name__ == '__main__':
    sys.exit(runner.main(phase=7, policies=('RR', 'PRIORITY', 'AGING')))
