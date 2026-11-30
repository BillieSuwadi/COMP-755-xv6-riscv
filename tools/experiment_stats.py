"""Run-level statistics; raw RISC-V time units are never converted to seconds."""
from collections import defaultdict
from itertools import combinations, permutations
import math
import random
import statistics


def describe(values):
    values=list(values)
    valid=[v for v in values if v is not None]
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in valid):
        raise ValueError('Statistics require finite numbers or None')
    return dict(n=len(valid),missing=len(values)-len(valid),
                mean=statistics.mean(valid) if valid else None,
                median=statistics.median(valid) if valid else None,
                stdev=statistics.stdev(valid) if len(valid)>1 else None,
                min=min(valid) if valid else None,max=max(valid) if valid else None)


DEFAULT_POLICIES = ('RR', 'PRIORITY')


def make_order(cases,repetitions,seed,policies=DEFAULT_POLICIES):
    rng=random.Random(seed)
    names=[c['name'] for c in cases]
    if policies == DEFAULT_POLICIES:
        initial={name:rng.randrange(2) for name in names}
    else:
        permutations_by_case = {}
        for name in names:
            sequences = list(permutations(policies))
            rng.shuffle(sequences)
            permutations_by_case[name] = sequences
    order=[]
    for rep in range(1,repetitions+1):
        shuffled=names.copy();rng.shuffle(shuffled)
        for name in shuffled:
            if policies == DEFAULT_POLICIES:
                sequence = policies if (initial[name]+rep-1)%2 == 0 else policies[::-1]
            else:
                sequences = permutations_by_case[name]
                sequence = sequences[(rep-1) % len(sequences)]
            for policy in sequence:
                order.append(dict(order_index=len(order)+1,pair_id=f'{name}-{rep}',
                                  case=name,repetition=rep,policy=policy,first_policy=sequence[0]))
    return order


def paired_differences(rows,metrics,policies=DEFAULT_POLICIES):
    pairs=defaultdict(dict)
    for r in rows:
        key=r['case'],r['repetition'];policy=r['policy']
        if policy not in policies or policy in pairs[key]:
            raise ValueError('Duplicate/invalid pair policy')
        pairs[key][policy]=r
    result=[]
    for (case,rep),pair in sorted(pairs.items()):
        if set(pair)!=set(policies):raise ValueError('Unpaired measurement')
        for baseline,treatment in combinations(policies, 2):
            for metric in metrics:
                a,b=pair[baseline][metric],pair[treatment][metric]
                describe([a,b])
                row=dict(case=case,repetition=rep,metric=metric)
                if policies == DEFAULT_POLICIES:
                    row.update(rr=a,priority=b)
                else:
                    row.update(direction=f'{treatment}-{baseline}',baseline=a,treatment=b)
                result.append(dict(row,delta=b-a if a is not None and b is not None else None))
    return result


def wake_delays(rows,worker_pids):
    workers=set(worker_pids);pending={};result=[]
    for r in rows:
        pid=r['pid']
        if pid not in workers:continue
        if r['event']=='WAKE':
            if pid in pending:raise ValueError('Repeated wake without RUN')
            pending[pid]=r
        elif r['event']=='RUN' and pid in pending:
            wake=pending.pop(pid)
            result.append(dict(pid=pid,wake_sequence=wake['sequence'],run_sequence=r['sequence'],
                               wake_time=wake['time'],run_time=r['time'],reason=wake['reason'],
                               delay_time=r['time']-wake['time'],delay_ticks=r['ticks']-wake['ticks']))
    if pending:raise ValueError('Unclosed worker wake interval')
    return result


def grouped_statistics(rows,keys,metrics):
    groups=defaultdict(list)
    for row in rows:groups[tuple(row[k] for k in keys)].append(row)
    return [dict(zip(keys,key),metric=metric,**describe(r[metric] for r in group))
            for key,group in sorted(groups.items()) for metric in metrics]


def summarize_differences(rows, group_keys=('case',)):
    """Describe paired deltas within each metric and comparison direction."""
    groups = defaultdict(list)
    for row in rows:
        key = tuple(row[name] for name in group_keys)
        groups[key, row['metric'], row.get('direction', 'PRIORITY-RR')].append(row['delta'])
    return [dict(zip(group_keys, key), metric=metric, direction=direction, **describe(values))
            for (key, metric, direction), values in sorted(groups.items())]


METRICS=(
    'mean_worker_waiting_time','mean_worker_waiting_ticks',
    'mean_worker_turnaround_time','mean_worker_turnaround_ticks',
    'mean_worker_response_time','mean_worker_runtime_time','mean_worker_sleeping_time',
    'max_worker_ready_wait_time','max_worker_ready_wait_ticks','long_wait_worker_count',
    'mean_worker_wake_delay_time','max_worker_wake_delay_time','worker_wake_count',
    'worker_dispatches','worker_context_switch_edges','worker_jain_time',
    'workers_per_million_time_units')
