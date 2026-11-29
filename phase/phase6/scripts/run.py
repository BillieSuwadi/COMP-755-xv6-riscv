#!/usr/bin/env python3
"""Prepare verified Phase5 evidence and optionally evaluate local Ollama output."""
import argparse
from copy import deepcopy
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools'))
from trace_dataset import read_json, load_trace_pair

ENDPOINT = 'http://127.0.0.1:11434'
UNIT = '百万原始 RISC-V time CSR 计数'
TASKS = {
    'tradeoff': '比较 cpu 和 mixed 的等待、周转与最长就绪等待。说明均值为什么会掩盖尾部，mixed 的周转是否同步改善。',
    'timeline': '利用 pressure 第一轮的事件和优先级31的分组统计，解释为何定时器抢占后仍可能选回高优先级任务，以及低优先级进程最终如何结束。',
    'limits': '结合 pressure 的 Jain 和 WAKE 数据解释为何不能据此判定调度过程始终公平、证明无限饥饿或直接衡量纯 I/O 延迟。区分启动响应与唤醒延迟。',
    'experiment': '基于 pressure 的实测尾部提出一个能检验饥饿缓解效果的后续对照实验，写出控制变量、要测的指标及可以推翻预期的结果。将预测与实测分开。',
}
REQUIRED = {
    'tradeoff': ['cpu.RR.wait.mean', 'cpu.PRIORITY.wait.mean',
                 'cpu.RR.tail.mean', 'cpu.PRIORITY.tail.mean',
                 'mixed.paired.turnaround.mean'],
    'timeline': ['pressure.trace.preempt_seq', 'pressure.trace.rerun_seq',
                 'pressure.trace.low_tail', 'pressure.trace.low_exit_seq',
                 'pressure.p31.RR.tail.mean', 'pressure.p31.PRIORITY.tail.mean'],
    'limits': ['pressure.PRIORITY.jain.mean', 'pressure.PRIORITY.wake.mean',
               'pressure.p31.PRIORITY.tail.mean'],
    'experiment': ['pressure.p31.RR.tail.mean', 'pressure.p31.PRIORITY.tail.mean'],
}
SCHEMA = {
    'type': 'object', 'additionalProperties': False, 'required': ['answers'],
    'properties': {'answers': {'type': 'array', 'minItems': len(TASKS), 'maxItems': len(TASKS),
        'items': {'type': 'object', 'additionalProperties': False,
            'required': ['id', 'explanation', 'citations'],
            'properties': {
                'id': {'type': 'string', 'enum': list(TASKS)},
                'explanation': {'type': 'string'},
                'citations': {'type': 'array', 'minItems': 1, 'items': {
                    'type': 'object', 'additionalProperties': False,
                    'required': ['fact_id', 'value'],
                    'properties': {'fact_id': {'type': 'string'}, 'value': {'type': 'number'}},
                }},
            },
        },
    }},
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n')


def build_summary(root):
    manifest = read_json(root / 'artifact-sha256.json')
    inputs = {}

    def checked(name):
        digest = sha(root / name)
        if manifest.get(name) != digest:
            raise ValueError(f'Phase5 archive hash mismatch: {name}')
        inputs[name] = digest
        return root / name

    def rows(name):
        with checked(name).open(newline='') as stream:
            return list(csv.DictReader(stream))

    config = read_json(checked('config.json'))
    audit = read_json(checked('audit.json'))
    metadata = read_json(checked('metadata.json'))
    attempts = rows('attempts.csv')
    cases = [case['name'] for case in config['cases']]
    policies = ('RR', 'PRIORITY')
    expected = {(case, policy, rep) for case in cases for policy in policies
                for rep in range(1, config['repetitions'] + 1)}
    actual = {(a['case'], a['policy'], int(a['repetition'])) for a in attempts}
    if (config['cpus'] != 1 or metadata['formal'] is not True or metadata['status'] != 'passed'
            or audit['status'] != 'passed' or audit['dropped'] != 0
            or len(attempts) != len(expected) or actual != expected
            or any(a['status'] != 'valid' for a in attempts)
            or len(expected) != metadata['valid_trials'] or len(expected) != audit['counts']['traces']):
        raise ValueError('Phase5 formal run, audit and ledger disagree')

    facts = {}

    def add(key, value, unit, source, scope, n=None):
        facts[key] = dict(value=value, unit=unit, source=source, scope=scope)
        if n is not None:
            facts[key]['n_runs'] = n

    def stat(key, row, source, scope, time_metric, fields):
        n = int(row['n'])
        if n != config['repetitions'] or int(row['missing']) != 0:
            raise ValueError(f'Missing repeats for {key}')
        for field in fields:
            value = float(row[field])
            add(f'{key}.{field}', round(value / 1e6 if time_metric else value, 6),
                UNIT if time_metric else 'Jain 指数', source, scope, n)

    metrics = {
        'mean_worker_waiting_time': 'wait', 'mean_worker_turnaround_time': 'turnaround',
        'max_worker_ready_wait_time': 'tail', 'mean_worker_wake_delay_time': 'wake',
        'worker_jain_time': 'jain',
    }
    for row in rows('statistics.csv'):
        metric = metrics.get(row['metric'])
        if metric and (metric != 'jain' or row['case'] == 'pressure'):
            prefix = f"{row['case']}.{row['policy']}.{metric}"
            fields = ('mean', 'stdev', 'min', 'max') if metric in ('wait', 'tail') else ('mean',)
            stat(prefix, row, 'statistics.csv', row['metric'], metric != 'jain', fields)
    for row in rows('paired_statistics.csv'):
        metric = metrics.get(row['metric'])
        if metric in ('wait', 'turnaround', 'tail'):
            if row['direction'] != 'PRIORITY-RR':
                raise ValueError('Unexpected paired direction')
            stat(f"{row['case']}.paired.{metric}", row, 'paired_statistics.csv',
                 f"PRIORITY−RR {row['metric']}", True, ('mean',))
    for row in rows('priority_statistics.csv'):
        if (row['case'], row['assigned_priority'], row['workload_role'], row['metric']) == (
                'pressure', '31', 'cpu', 'max_ready_wait_time'):
            stat(f"pressure.p31.{row['policy']}.tail", row, 'priority_statistics.csv',
                 '优先级31的最长连续就绪等待', True, ('mean', 'min', 'max'))

    sample = next(a for a in attempts if (a['case'], a['policy'], a['repetition'])
                  == ('pressure', 'PRIORITY', '1'))
    prefix = sample['artifact_dir']
    trace_name = prefix + '/trace.csv'
    meta, events, _ = load_trace_pair(checked(trace_name), checked(prefix + '/trace-meta.json'))
    if meta['policy'] != 'PRIORITY':
        raise ValueError('Unexpected pressure trace policy')
    low_wake = next(r for r in events if r['event'] == 'WAKE' and r['priority'] == 31)
    low_run = next(r for r in events if r['event'] == 'RUN' and r['pid'] == low_wake['pid']
                   and r['sequence'] > low_wake['sequence'])
    low_exit = next(r for r in events if r['event'] == 'EXIT' and r['pid'] == low_wake['pid'])
    preempt, rerun = next((a, b) for a, b in zip(events, events[1:])
                          if a['event'] == 'PREEMPT' and a['reason'] == 'TIMER'
                          and b['event'] == 'RUN' and a['pid'] == b['pid'] and b['priority'] == 0
                          and low_wake['sequence'] < a['sequence'] < low_run['sequence'])
    scope = f"pressure PRIORITY 第一轮，PID {preempt['pid']} 优先级0，PID {low_run['pid']} 优先级31"
    for key, event in [('preempt_seq', preempt), ('rerun_seq', rerun), ('low_wake_seq', low_wake),
                       ('low_run_seq', low_run), ('low_exit_seq', low_exit)]:
        add('pressure.trace.' + key, event['sequence'], '事件序号', trace_name, scope)
    add('pressure.trace.low_tail', round((low_run['time'] - low_wake['time']) / 1e6, 6),
        UNIT, trace_name, scope)
    for required in REQUIRED.values():
        if not set(required) <= facts.keys():
            raise ValueError('Phase5 archive lacks evidence needed for evaluation')
    return dict(schema_version=1, context=dict(
        batch=root.name if root.name != 'results' else metadata['started_utc'],
        cpus=config['cpus'], valid_trials=len(attempts), repetitions_per_policy=config['repetitions'],
        dropped_events=audit['dropped'], cases=config['cases'],
        method='同场景同轮次配对，依次启动 QEMU；每个运行是一个观测单位，标准差为样本标准差。',
        limits=[
            '时间列的百万 CSR 计数没有换算为秒。累计就绪等待和最长连续就绪区间是不同指标。',
            '启动 response 是 CREATE→首次 RUN，可能早于设置优先级。',
            'WAKE→RUN 包含启动门、pause 和其他内核等待，无法单独衡量纯 I/O。',
            '生命周期 Jain 描述累计份额。固定工作完成不说明运行期间始终公平。',
            '较小优先级数值先运行。无 aging。有限等待可展示风险；无限饥饿需另行验证。',
            '仅 CPUS=1、固定工作负载。每组六次用于描述比较，未执行显著性检验。',
        ]),
        thresholds={'long_ready_interval_raw_csr': config['ready_wait_threshold_time']},
        facts=facts, input_sha256=inputs)


def prompt_facts(summary, tasks=TASKS):
    required_keys = {key for task in tasks for key in REQUIRED[task]}
    return {key: fact for key, fact in summary['facts'].items()
            if key in required_keys
            or ('tradeoff' in tasks and key.startswith(('cpu.', 'mixed.')) and key.endswith('.mean'))
            or ('timeline' in tasks and key.startswith('pressure.trace.'))}


def evaluate(answer, summary, tasks=TASKS):
    errors = []
    seen = set()
    count = 0
    if not isinstance(answer, dict) or set(answer) != {'answers'} or not isinstance(answer['answers'], list):
        return dict(passed=False, errors=['Expected one object containing an answers array'], checked_citations=0)
    shown = prompt_facts(summary, tasks)
    for row in answer['answers']:
        if not isinstance(row, dict) or set(row) != {'id', 'explanation', 'citations'}:
            errors.append('Invalid answer shape')
            continue
        task = row['id']
        if not isinstance(task, str) or task not in tasks or task in seen:
            errors.append(f'Unknown or duplicate task: {task}')
            continue
        seen.add(task)
        if not isinstance(row['explanation'], str) or not row['explanation'].strip():
            errors.append(f'{task}: missing explanation')
        if not isinstance(row['citations'], list):
            errors.append(f'{task}: citations must be an array')
            continue
        cited = set()
        for citation in row['citations']:
            if not isinstance(citation, dict) or set(citation) != {'fact_id', 'value'}:
                errors.append(f'{task}: invalid citation shape')
                continue
            key, value = citation['fact_id'], citation['value']
            fact = shown.get(key) if isinstance(key, str) else None
            if fact is None or key in cited or type(value) not in (float, int) or value != fact['value']:
                errors.append(f'{task}: invalid reference or value for {key}')
                continue
            cited.add(key)
            count += 1
        missing = set(REQUIRED[task]) - cited
        if missing:
            errors.append(f'{task}: missing {sorted(missing)}')
    if seen != set(tasks):
        errors.append(f'Missing tasks: {sorted(set(tasks) - seen)}')
    return dict(passed=not errors, errors=errors, checked_citations=count,
                semantic_review='required for explanation and causal claims')


def prompt_text(summary, tasks=TASKS):
    shown = prompt_facts(summary, tasks)
    extra = {
        'tradeoff': [key for key in shown if key.startswith(('cpu.', 'mixed.'))],
        'timeline': ['pressure.trace.low_wake_seq', 'pressure.trace.low_run_seq'],
        'limits': [],
        'experiment': [],
    }
    guidance = {
        'tradeoff': '逐个场景以 RR 为基线，分别核对 wait、turnaround 和 tail 的变化方向。paired 的符号采用 Priority 减 RR。',
        'timeline': '将本轮事件与跨轮次统计分开。根据优先级和事件顺序说明为什么低优先级进程未在抢占后立即运行。',
        'limits': '分别写出启动响应与 WAKE 延迟的起止事件，再解释累计份额及有限观察范围。',
        'experiment': '指定比较的策略和固定条件。使用低优先级的最长连续就绪等待检验饥饿缓解，另测高优先级周转作为代价。',
    }
    blocks = []
    for task in tasks:
        question = TASKS[task]
        required = REQUIRED[task]
        evidence = []
        for key in dict.fromkeys([*required, *extra[task]]):
            fact = shown[key]
            label = '必引' if key in required else '可引'
            evidence.append(f"- {label} {key} = {fact['value']} [{fact['unit']}]")
        blocks.append(f"题目 {task}\n{question}\n{guidance[task]}\n" + '\n'.join(evidence))
    context = summary['context']
    return (
        '你是操作系统课程的实验分析助手。用中文作答，每题解释约三句。'
        '使用 JSON 对象 {"answers":[{"id":"题目ID","explanation":"解释",'
        '"citations":[{"fact_id":"证据编号","value":原数值}]}]}。'
        f'本次回答 {len(tasks)} 道题。每题 citations 必须包括本题每一条标记为必引的证据，value 按原数值填写。'
        '正文使用证据编号或正确的变化方向。复核全部题目和必引条目后提交。'
        '区分观测、机制解释和待验证假设，遇到证据不足时写明。\n\n'
        f"实验 CPUS={context['cpus']}，每场景每策略 {context['repetitions_per_policy']} 次。"
        '\n' + context['method'] + '\n' + '\n'.join(context['limits']) +
        '\n\n' + summary['facts']['pressure.trace.preempt_seq']['scope'] +
        f"。实验长等待告警阈值为 {summary['thresholds']['long_ready_interval_raw_csr']} 原始 CSR 计数。"
        '\n\n配置\n' + json.dumps(context['cases'], ensure_ascii=False) +
        '\n\n' + '\n\n'.join(blocks)
    )


def offline_report(summary):
    facts = summary['facts']

    def val(key):
        return facts[key]['value']

    return f"""# Phase6 离线解读

每个数值按原始 CSR 计数除以一百万列示，每场景每策略各六次。

CPU 场景中，RR 到 Priority 的平均等待从 {val('cpu.RR.wait.mean')} 变为 {val('cpu.PRIORITY.wait.mean')}，最长连续就绪等待的运行均值从 {val('cpu.RR.tail.mean')} 变为 {val('cpu.PRIORITY.tail.mean')}。平均等待改善和尾部恶化可以同时出现。

压力实验中，优先级31的最长就绪等待从 {val('pressure.p31.RR.tail.mean')} 增至 {val('pressure.p31.PRIORITY.tail.mean')}。第一轮轨迹在序号 {val('pressure.trace.preempt_seq')} 抢占高优先级任务，随后在序号 {val('pressure.trace.rerun_seq')} 再次调度它，而低优先级任务最终在序号 {val('pressure.trace.low_exit_seq')} 退出。这组有限运行展示饥饿风险。

可以在相同 CPUS=1、相同负载、相同测量协议下比较静态优先级和带 aging 的优先级，预先记录低优先级最长连续等待与高优先级周转。若前者没有下降，就缺少 aging 缓解该案例尾部等待的证据。
"""


def api(path, timeout, payload=None):
    request = Request(ENDPOINT + path,
                      data=None if payload is None else json.dumps(payload).encode(),
                      headers={'Content-Type': 'application/json'})
    with build_opener(ProxyHandler({})).open(request, timeout=timeout) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-root', type=Path, default=ROOT / 'phase/phase5/results')
    parser.add_argument('--output-root', type=Path, default=ROOT / 'phase/phase6/runs')
    parser.add_argument('--model', help='Installed Ollama model name. Omit for offline generation.')
    parser.add_argument('--task', choices=TASKS, help='Send one question for a focused evaluation.')
    parser.add_argument('--timeout', type=int, default=1200)
    args = parser.parse_args()
    if args.timeout < 1:
        parser.error('--timeout must be positive')

    summary = build_summary(args.input_root)
    tasks = (args.task,) if args.task else tuple(TASKS)
    prompt = prompt_text(summary, tasks)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out = args.output_root / f'{stamp}-{uuid4().hex[:8]}'
    out.mkdir(parents=True)
    print(out.resolve(), flush=True)
    write_json(out / 'summary.json', summary)
    (out / 'prompt.txt').write_text(prompt)
    (out / 'offline.md').write_text(offline_report(summary))
    if not args.model:
        write_json(out / 'status.json', {'mode': 'offline', 'status': 'prepared'})
        return 0

    status = {'mode': 'ollama', 'model': args.model, 'endpoint': ENDPOINT, 'status': 'running',
              'runner_sha256': sha(Path(__file__)), 'tasks': tasks}
    write_json(out / 'status.json', status)
    try:
        version = api('/api/version', 5)
        installed = api('/api/tags', 5)['models']
        model = next((m for m in installed if m['name'] == args.model), None)
        if model is None:
            raise ValueError('Model is absent from the local Ollama model list')
        write_json(out / 'model.json', dict(server=version, model=model))
        schema = deepcopy(SCHEMA)
        answers = schema['properties']['answers']
        answers.update(minItems=len(tasks), maxItems=len(tasks))
        answers['items']['properties']['id']['enum'] = list(tasks)
        answers['items']['properties']['citations']['minItems'] = min(len(REQUIRED[t]) for t in tasks)
        payload = {'model': args.model, 'messages': [{'role': 'user', 'content': prompt}],
                   'format': schema, 'stream': False, 'keep_alive': 0,
                   'options': {'temperature': 0, 'seed': 42, 'num_ctx': 8192, 'num_predict': 2304}}
        write_json(out / 'request.json', payload)
        reply = api('/api/chat', args.timeout, payload)
        write_json(out / 'response.json', reply)
        content = reply['message']['content']
        (out / 'answer.txt').write_text(content + '\n')
        answer = read_json(out / 'answer.txt')
        result = evaluate(answer, summary, tasks)
        if reply.get('done_reason') != 'stop' or reply.get('model') != args.model:
            result['passed'] = False
            result['errors'].append('Unexpected model identity or completion reason')
        write_json(out / 'evaluation.json', result)
        status['status'] = 'citations_passed' if result['passed'] else 'evaluation_failed'
        return 0 if result['passed'] else 1
    except (URLError, OSError, KeyError, ValueError) as error:
        status.update(status='failed', error=str(error))
        print(f'Ollama evaluation failed: {error}', file=sys.stderr)
        return 1
    finally:
        write_json(out / 'status.json', status)


if __name__ == '__main__':
    sys.exit(main())
