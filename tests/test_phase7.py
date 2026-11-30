"""Validate the new policy and balanced blocks with hand-authored cases."""
from collections import Counter
from itertools import permutations
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from experiment_stats import make_order, paired_differences
from scheduler_rules import check_decisions

POLICIES = ('RR', 'PRIORITY', 'AGING')


class Phase7Tests(unittest.TestCase):
    def test_each_order_occurs_once_per_case(self):
        cases = [{'name': 'pressure'}, {'name': 'cpu'}]
        order = make_order(cases, 6, 42, policies=POLICIES)
        self.assertEqual(len(order), 36)
        groups = [order[i:i+3] for i in range(0, len(order), 3)]
        for group in groups:
            self.assertEqual(len({row['pair_id'] for row in group}), 1)
        for case in cases:
            actual = Counter(tuple(row['policy'] for row in group)
                             for group in groups if group[0]['case'] == case['name'])
            self.assertEqual(actual, Counter(permutations(POLICIES)))

    def test_paired_deltas_require_all_three_strategies(self):
        rows = [dict(case='pressure', repetition=1, policy=p, wait=v)
                for p, v in zip(POLICIES, (1, 12, 8))]
        differences = paired_differences(rows, ['wait'], policies=POLICIES)
        self.assertEqual({r['direction']: r['delta'] for r in differences},
                         {'PRIORITY-RR': 11, 'AGING-RR': 7, 'AGING-PRIORITY': -4})
        with self.assertRaises(ValueError):
            paired_differences(rows[:-1], ['wait'], policies=POLICIES)

    def test_boost_depends_on_continuous_ready_ticks(self):
        def event(pid, kind, state, base, tick):
            return dict(pid=pid, event=kind, priority=base, new_state=state,
                        sequence=0, ticks=tick)

        rows = [
            event(2, 'READY', 'RUNNABLE', 31, 10),
            event(3, 'READY', 'RUNNABLE', 0, 10),
            event(3, 'RUN', 'RUNNING', 0, 10),
            event(3, 'PREEMPT', 'RUNNABLE', 0, 18),
            event(2, 'RUN', 'RUNNING', 31, 18),
        ]
        result = check_decisions(rows, 'AGING')
        self.assertEqual(result['aging_overrides'], 1)
        self.assertEqual(result['max_age_reduction'], 31)
        rows[-1] = event(2, 'RUN', 'RUNNING', 31, 17)
        with self.assertRaises(ValueError):
            check_decisions(rows, 'AGING')
        rows[-1] = event(2, 'RUN', 'RUNNING', 31, 18)
        rows += [event(2, 'PREEMPT', 'RUNNABLE', 31, 19),
                 event(2, 'RUN', 'RUNNING', 31, 19)]
        with self.assertRaises(ValueError):
            check_decisions(rows, 'AGING')

    def test_aging_rotation_checks_tied_best_candidates(self):
        def event(pid, kind, state, tick):
            return dict(pid=pid, event=kind, priority=16, new_state=state,
                        sequence=0, ticks=tick)

        rows = [event(pid, 'READY', 'RUNNABLE', 10) for pid in (2, 3, 4)]
        rows += [event(2, 'RUN', 'RUNNING', 10), event(2, 'PREEMPT', 'RUNNABLE', 11)]
        indices = {2: 0, 3: 1, 4: 2}
        self.assertEqual(check_decisions(
            rows + [event(3, 'RUN', 'RUNNING', 11)], 'AGING', indices
        )['tie_rotation_checks'], 1)
        with self.assertRaisesRegex(ValueError, 'rotation'):
            check_decisions(rows + [event(4, 'RUN', 'RUNNING', 11)], 'AGING', indices)

    def test_priority_deltas_are_not_pooled_across_metrics(self):
        from experiment_stats import summarize_differences

        rows = [dict(case='pressure', assigned_priority=31, metric=metric,
                     direction='AGING-PRIORITY', delta=value)
                for metric, values in [('max_ready_wait_time', [-100, -300]),
                                       ('dispatch_count', [2, 4])]
                for value in values]
        stats = summarize_differences(rows, ('case', 'assigned_priority'))
        self.assertEqual({r['metric']: (r['n'], r['mean']) for r in stats},
                         {'max_ready_wait_time': (2,-200), 'dispatch_count': (2,3)})
