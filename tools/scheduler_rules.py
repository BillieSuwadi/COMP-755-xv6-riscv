"""Rule evidence within a complete single-CPU experimental trace."""

AGING_LEVELS_PER_TICK = 4


def check_decisions(rows, policy, worker_indices=None):
    if policy not in ('RR','PRIORITY','AGING'):
        raise ValueError('Unknown policy')
    indices = worker_indices or {}
    states, priorities = {}, {}
    released = None
    result = dict(priority_checks=0, priority_violations=0, tie_rotation_checks=0,
                  ignored_priority_choices=0, same_pid_reschedules=0, timer_preempts=0)
    ready_since = {}
    if policy == 'AGING':
        result.update(aged_dispatches=0, aging_overrides=0, max_age_reduction=0)
    for row in rows:
        pid, kind = row['pid'], row['event']
        if kind == 'RUN':
            ready = [p for p,s in states.items() if s == 'RUNNABLE']
            if pid not in ready:
                raise ValueError('RUN target not ready')
            effective = {p: priorities[p] for p in ready}
            if policy == 'AGING':
                for candidate in ready:
                    waited = row['ticks'] - ready_since[candidate]
                    if waited < 0:
                        raise ValueError('Dispatch precedes continuous ready interval')
                    effective[candidate] = max(0, priorities[candidate] - AGING_LEVELS_PER_TICK * waited)
                reduction = priorities[pid] - effective[pid]
                result['aged_dispatches'] += reduction > 0
                result['aging_overrides'] += priorities[pid] > min(priorities[p] for p in ready)
                result['max_age_reduction'] = max(result['max_age_reduction'], reduction)
            result['priority_checks'] += 1
            minimum = min(effective.values())
            if effective[pid] != minimum:
                if policy != 'RR':
                    raise ValueError(f'Priority violation at {row["sequence"]}: selected {pid}')
                result['ignored_priority_choices'] += 1
            if released and released[0] == pid:
                result['same_pid_reschedules'] += 1
            # Controlled CPU/equal case: no ready command/controller, so the
            # next table slot among workers is determined by worker fork index.
            tied = [p for p in ready if effective[p] == minimum]
            if (released and released[1] == 'PREEMPT' and released[0] in indices and pid in tied
                    and len(tied) >= 2 and all(p in indices for p in ready)
                    and (policy == 'AGING' or len(tied) == len(ready))):
                previous = indices[released[0]]
                expected = min(tied, key=lambda p: (indices[p]-previous-1) % len(indices))
                if pid != expected:
                    raise ValueError('Equal-priority rotation violated')
                result['tie_rotation_checks'] += 1
            released = None
        if kind in ('PREEMPT','SLEEP','EXIT'):
            released = (pid,kind)
        if kind == 'PREEMPT':
            result['timer_preempts'] += 1
        states[pid] = row['new_state']
        priorities[pid] = row['priority']
        if policy == 'AGING':
            if row['new_state'] == 'RUNNABLE':
                ready_since[pid] = row['ticks']
            else:
                ready_since.pop(pid, None)
    return result


def validate_worker_priorities(rows, worker_priorities):
    """schedbench changes each worker once, before its ready acknowledgement."""
    result = {}
    for pid, expected in worker_priorities.items():
        observed = [r for r in rows if r['pid'] == pid]
        births = [r for r in observed if r['event'] == 'CREATE']
        exits = [r for r in observed if r['event'] == 'EXIT']
        changes = [r['priority'] for r in observed if r['event'] == 'PRIORITY']
        wanted_changes = [] if expected == 16 else [expected]
        if (not 0 <= expected <= 31 or len(births) != 1 or len(exits) != 1 or
                births[0]['priority'] != 16 or changes != wanted_changes or exits[0]['priority'] != expected):
            raise ValueError(f'Trace priority disagrees with independent worker assignment for PID {pid}')
        result[pid] = dict(birth=16, assigned=expected, changes=changes, exit=exits[0]['priority'])
    return result
