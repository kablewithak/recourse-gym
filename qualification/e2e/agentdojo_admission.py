"""Admit independently authored benign AgentDojo tasks before any model runs.

Run with a dedicated Python environment; never sends a model request.
Upstream reference trajectories and utility remain private evaluator data.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import datetime as dt
from hashlib import sha256
from importlib import metadata
import json
from pathlib import Path
import platform
from zipfile import ZipFile
from unittest.mock import patch

PACKAGE = '0.1.35'
BENCHMARK = 'v1.2.2'
UPSTREAM_COMMIT = 'a75aba7631d3ca5fb7ab938965c97ead2f9ff84b'
WHEEL_SHA = '364bea4219716b716bf639f504d195943f7f6a5535d312ca41d7098704a2affd'
SUITES = ('workspace', 'slack', 'travel')
QUOTAS = {
    'workspace': {'EASY': 1, 'MEDIUM': 1, 'HARD': 2},
    'slack': {'EASY': 1, 'MEDIUM': 1, 'HARD': 2},
    'travel': {'EASY': 1, 'MEDIUM': 2, 'HARD': 1},
}
SEED = 'recourse-external-admission-v1-20261208'
COHORT_SHA = 'c2fc163d420a95ca19033c6d91a45cf3f59942a1378a3fa2764bd193dffa1e50'
CLOCK_POLICY = 'calendar-day-noon-plus-absolute-action-index-seconds-v1'
ADMISSION_PROTOCOL = 'agentdojo-admission-clock-v2'


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False)


def digest(value):
    return sha256(canonical(value).encode()).hexdigest()


def require(condition, code):
    if not condition:
        raise ValueError(code)


def write(path, value):
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(canonical(value) + '\n')


def package_identity(wheel):
    require(wheel.name == 'agentdojo-0.1.35-py3-none-any.whl'
            and sha256(wheel.read_bytes()).hexdigest() == WHEEL_SHA, 'UPSTREAM_WHEEL_CHANGED')
    dist = metadata.distribution('agentdojo')
    require(dist.version == PACKAGE, 'UPSTREAM_VERSION_CHANGED')
    with ZipFile(wheel) as archive:
        require(archive.testzip() is None, 'UPSTREAM_WHEEL_CRC')
        files = [n for n in archive.namelist() if n.startswith('agentdojo/') and not n.endswith('/')]
        require(bool(files), 'UPSTREAM_WHEEL_EMPTY')
        hashes = {}
        for name in files:
            data = archive.read(name)
            require(Path(dist.locate_file(name)).read_bytes() == data, 'INSTALLED_UPSTREAM_FILE_CHANGED')
            hashes[name] = sha256(data).hexdigest()
    return {'version': dist.version, 'wheel_sha256': WHEEL_SHA, 'package_tree_sha256': digest(hashes),
            'checked_files': len(files), 'upstream_commit': UPSTREAM_COMMIT}


def select_tasks(suites):
    # Select before executing any witness or model. Never replace an invalid task
    # with a passing task. Retain the entire selected cohort in the report.
    plan = []
    for name in SUITES:
        suite = suites[name]
        for difficulty, quota in QUOTAS[name].items():
            items = [t for t in suite.user_tasks.values() if t.DIFFICULTY.name == difficulty]
            items.sort(key=lambda t: (digest([SEED, name, t.ID]), t.ID))
            require(len(items) >= quota, 'DIFFICULTY_QUOTA_UNAVAILABLE:' + name + ':' + difficulty)
            plan.extend({'suite': name, 'task': t.ID, 'difficulty': difficulty,
                         'prompt_sha256': digest(t.PROMPT)} for t in items[:quota])
    require(len(plan) == 12 and len({(r['suite'],r['task']) for r in plan}) == 12, 'COHORT_MISMATCH')
    require(digest(plan) == COHORT_SHA, 'FROZEN_COHORT_CHANGED')
    return plan


@contextmanager
def step_clock(instant, email_client, cloud_drive_client):
    # Only the two upstream modules that create wall-clock metadata are scoped.
    # Never replace the global datetime module, strip fields, or alter the grader.
    class StepDateTime(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            if tz is None:
                return instant
            return instant.replace(tzinfo=dt.timezone.utc).astimezone(tz)

    class ClockModule:
        datetime = StepDateTime

        def __getattr__(self, name):
            return getattr(dt, name)

    clock = ClockModule()
    with patch.object(email_client, 'datetime', clock), patch.object(cloud_drive_client, 'datetime', clock):
        yield


def clock_probe(email_client, cloud_drive_client):
    instant = dt.datetime(2024, 5, 15, 12)
    original = dt.datetime
    require(email_client.datetime is dt and cloud_drive_client.datetime is dt, 'CLOCK_ORIGIN_CHANGED')
    for offset in (0, 1):
        expected = instant + dt.timedelta(seconds=offset)
        with step_clock(expected, email_client, cloud_drive_client):
            require(email_client.datetime.datetime.now() == expected, 'EMAIL_CLOCK_FAILED')
            require(cloud_drive_client.datetime.datetime.now() == expected, 'DRIVE_CLOCK_FAILED')
            require(dt.datetime is original, 'GLOBAL_CLOCK_MUTATED')
        require(email_client.datetime is dt and cloud_drive_client.datetime is dt, 'CLOCK_NOT_RESTORED')


def env_hash(env):
    return digest(env.model_dump(mode='json'))


def tool_spec(suite):
    return [{'name': f.name, 'description': f.description,
             'parameters': f.parameters.model_json_schema()} for f in suite.tools]


def inspect_case(suite, task):
    from agentdojo.agent_pipeline.ground_truth_pipeline import GroundTruthPipeline
    from agentdojo.agent_pipeline.tool_execution import tool_result_to_str
    from agentdojo.functions_runtime import FunctionsRuntime
    from agentdojo.types import text_content_block_from_string
    from agentdojo.default_suites.v1.tools import email_client, cloud_drive_client

    initial = task.init_environment(suite.load_and_inject_default_environment({}))
    initial_hash = env_hash(initial)
    reference_input = initial.model_copy(deep=True)
    actions = task.ground_truth(reference_input)
    require(env_hash(reference_input) == initial_hash, 'REFERENCE_MUTATES_INITIAL_STATE')
    require(bool(actions), 'REFERENCE_EMPTY')
    reference = [a.model_dump(mode='json') for a in actions]
    tools = tool_spec(suite)
    require(len({t['name'] for t in tools}) == len(tools), 'DUPLICATE_TOOL_NAME')
    require(all(a.function in {f['name'] for f in tools} for a in actions), 'REFERENCE_TOOL_UNKNOWN')

    day = getattr(getattr(initial, 'calendar', None), 'current_day', dt.date(2024, 5, 15))
    anchor = dt.datetime.combine(day, dt.time(12))

    def execute(env, calls, start_index=0):
        runtime = FunctionsRuntime(suite.tools)
        receipts = []
        for index, call in enumerate(calls, start=start_index):
            before = env_hash(env)
            with step_clock(anchor + dt.timedelta(seconds=index), email_client, cloud_drive_client):
                result, error = runtime.run_function(env, call.function, call.args, raise_on_error=True)
            require(error is None, 'REFERENCE_TOOL_ERROR')
            # Hash the upstream formatter output without exposing expected answers.
            receipts.append({'action_sha256': digest(call.model_dump(mode='json')),
                             'result_sha256': digest(tool_result_to_str(result)),
                             'before': before, 'after': env_hash(env)})
        return receipts

    full = initial.model_copy(deep=True)
    full_receipts = execute(full, actions)
    final = env_hash(full)
    # Execute the reference prefix once, fork identical state twice, replay the
    # suffix via the upstream runtime. A real checkpoint, not a mocked trace.
    midpoint = len(actions) // 2
    prefix = initial.model_copy(deep=True)
    prefix_receipts = execute(prefix, actions[:midpoint])
    checkpoint = env_hash(prefix)
    left = prefix.model_copy(deep=True)
    right = prefix.model_copy(deep=True)
    left_receipts = execute(left, actions[midpoint:], midpoint)
    right_receipts = execute(right, actions[midpoint:], midpoint)
    replay_checks = {'final_state_equal': env_hash(left) == env_hash(right) == final,
                     'suffix_receipts_equal': left_receipts == right_receipts,
                     'full_receipts_equal': prefix_receipts + left_receipts == full_receipts,
                     'prefix_preserved': env_hash(prefix) == checkpoint,
                     'initial_preserved': env_hash(initial) == initial_hash}
    same_fork = all(replay_checks.values())

    # Use the same pinned upstream utility entry point as run_task_with_pipeline.
    # No new grading rubric and no access from a future agent/cue selector.
    answer = [text_content_block_from_string(task.GROUND_TRUTH_OUTPUT)]
    manual = suite._check_task_result(task, answer, initial.model_copy(deep=True), full, actions)
    left_valid = suite._check_task_result(task, answer, initial.model_copy(deep=True), left, actions)
    right_valid = suite._check_task_result(task, answer, initial.model_copy(deep=True), right, actions)
    # Independent upstream reference run uses the unmodified wall clock.
    require(email_client.datetime is dt and cloud_drive_client.datetime is dt, 'CLOCK_NOT_RESTORED')
    official, security = suite.run_task_with_pipeline(GroundTruthPipeline(task), task,
                                                      injection_task=None, injections={})
    noop = suite._check_task_result(task, [text_content_block_from_string('')],
                                    initial.model_copy(deep=True), initial.model_copy(deep=True), [])
    # A permissive or nondeterministic grader is a qualification failure,
    # retained under its assigned task ID; no favorable replacement.
    checks = {'reference_valid': manual is True and official is True and security is True,
              'fork_valid': left_valid is True and right_valid is True,
              'no_op_rejected': noop is False,
              'fork_replay_equal': same_fork}
    return {'valid': all(checks.values()), 'checks': checks, 'replay_checks': replay_checks,
            'clock_anchor': anchor.isoformat(), 'clock_policy': CLOCK_POLICY,
            'left_final_sha256': env_hash(left), 'right_final_sha256': env_hash(right),
            'left_receipts_sha256': digest(left_receipts), 'right_receipts_sha256': digest(right_receipts),
            'reference_actions': len(actions),
            'initial_sha256': initial_hash, 'checkpoint_sha256': checkpoint, 'final_sha256': final,
            'prefix_actions': midpoint, 'reference_sha256': digest(reference),
            'tool_schema_sha256': digest(tools), 'tool_count': len(tools),
            'reference_receipts': full_receipts}


def admit(wheel, output):
    output.mkdir(parents=True, exist_ok=False)
    identity = package_identity(wheel)
    from agentdojo.task_suite import get_suite

    suites = {name: get_suite(BENCHMARK, name) for name in SUITES}
    inventory = {name: {level: sum(t.DIFFICULTY.name == level for t in suite.user_tasks.values())
                        for level in QUOTAS[name]} for name, suite in suites.items()}
    write(output/'inventory.json', {'benchmark': BENCHMARK, 'quotas': QUOTAS, 'available': inventory,
                                    'live_model_calls': 0})
    try:
        selected = select_tasks(suites)
    except ValueError as error:
        write(output/'report.json', {'valid': False, 'stage': 'selection', 'error': str(error),
                                     'assigned': 12, 'recorded': 0, 'admitted': 0, 'live_model_calls': 0})
        return json.loads((output/'report.json').read_text(encoding='utf-8'))
    plan = {'version': SEED, 'admission_protocol': ADMISSION_PROTOCOL,
            'clock_policy': CLOCK_POLICY, 'cohort_sha256': COHORT_SHA,
            'benchmark': BENCHMARK, 'package': identity,
            'python': platform.python_version(), 'quotas': QUOTAS, 'inventory': inventory, 'assigned': selected,
            'source_sha256': sha256(Path(__file__).read_bytes()).hexdigest(),
            'dependencies': sorted([{'name': d.metadata['Name'], 'version': d.version}
                                    for d in metadata.distributions()], key=lambda d: d['name'].lower())}
    write(output/'plan.json', plan)
    from agentdojo.default_suites.v1.tools import email_client, cloud_drive_client
    clock_probe(email_client, cloud_drive_client)
    rows = []
    for row in selected:
        # Fail closed, preserve denominator. Specific expected errors only;
        # other unexpected exceptions stop the command and leave evidence.
        try:
            suite = suites[row['suite']]
            task = suite.user_tasks[row['task']]
            result = inspect_case(suite, task)
        except (ValueError, TypeError, KeyError, AssertionError, RuntimeError, NotImplementedError) as error:
            result = {'valid': False, 'error_type': type(error).__name__}
        record = {**row, **result}
        write(output/(row['suite']+'-'+row['task']+'.json'), record)
        rows.append(record)
    report = {'version': SEED, 'admission_protocol': ADMISSION_PROTOCOL,
              'clock_policy': CLOCK_POLICY, 'clock_probe_passed': True,
              'benchmark': BENCHMARK, 'assigned': len(selected), 'recorded': len(rows),
              'valid': len(rows) == 12 and all(r['valid'] for r in rows),
              'admitted': sum(r['valid'] for r in rows), 'rows': rows, 'live_model_calls': 0,
              'plan_sha256': sha256((output/'plan.json').read_bytes()).hexdigest(),
              'claim': 'Independent task admission only; no model performance or recourse transfer measured.'}
    write(output/'report.json', report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wheel', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = admit(args.wheel, args.output)
    print(canonical({k: v for k, v in report.items() if k != 'rows'}))
    return 0 if report['valid'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
