"""G4.10 exploratory semantic repair campaign; credit-only, one shot."""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal
from hashlib import sha256
import os
from pathlib import Path
from random import Random
from subprocess import TimeoutExpired
from time import monotonic

from .continuation import receipt_totals, tree_digest
from .discovery_execution import summarize
from .provider import (MODEL, SEMANTIC_PROTOCOL, RESERVATION, Meter, NativeShapeError,
                       ProviderError, SubQ, canonical, payload_for, strict_json)
from .provider_qualification import qualify_provider
from .semantic_episode import BUDGET, TEST_LIMIT, SCENARIOS, Episode
from .semantic_isolation import IsolationError, WORKER, image_id
from .semantic_protocol import ARMS, messages
from .study import file_hash, require, source_hashes, write

VERSION = 'semantic-live-v1'
CAP = Decimal('5.00')  # new proposed aggregate credit-only allocation; old meter cap unchanged
SEED = 20261207
MARKER = 'g410-semantic-started.json'
EPISODE_REPORT = '619589605a8bbe157736ec29a446c21901a3d0434285c251e0be91ce2c3f4483'
IMAGE_ID = 'sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3'
ARCHIVES = (
    ('g47', '5fe7489989418651c8e3f58ae36f15d86514e8f10b3bfbc91f88d03529088d34',
     Decimal('0.20571162'), 4, 747, 743),
    ('g48', '51ebeb2b1d4a403c545dde949028b4f53d83631a37183673ab6a0b3fff9551c9',
     Decimal('0.33987674'), 0, 589, 589),
    ('g49', 'bd85d0c5b8234d4b25aad19e35358eeb8b18430beec8a18024fba486d6f9304f',
     Decimal('0.01408500'), 1, 14, 13),
)
# Only known model-output errors are behavioral. Provider identity, transport,
# receipt, budget and local isolation errors are not model-task failures.
BEHAVIORAL = frozenset({
    'NATIVE_NO_ACTION', 'NATIVE_CALL_COUNT', 'NATIVE_ARGUMENT_SHAPE',
    'ACTION_NOT_ALLOWED', 'INVALID_NATIVE_ARGUMENTS', 'UNKNOWN_NATIVE_ARGUMENT',
    'INVALID_TYPED_ACTION', 'INVALID_NATIVE_DECISION_JSON',
    'INVALID_ASSISTANT_MESSAGE', 'UNEXPECTED_FINISH_REASON', 'OUTPUT_LIMIT',
    'CORRECTION_ACTION_MISMATCH',
})


def load(path: Path):
    return strict_json(path.read_bytes())


def request_hash(history, arm):
    return sha256(canonical(payload_for(SEMANTIC_PROTOCOL, messages(history, arm))).encode()).hexdigest()


def prepare(episode_report: Path, roots: tuple[Path, Path, Path]):
    require(file_hash(episode_report) == EPISODE_REPORT, 'EPISODE_REPORT_MISMATCH')
    report = load(episode_report)
    isolation = report['isolation']
    require(report['valid'] and isolation['valid'] and len(report['checks']) == len(isolation['checks']) == 9
            and all(report['checks'].values()) and all(isolation['checks'].values())
            and report['live_calls'] == isolation['live_calls'] == 0
            and report['action_budget'] == BUDGET and report['public_test_limit'] == TEST_LIMIT,
            'EPISODE_NOT_QUALIFIED')
    require(isolation['image_id'] == image_id() == IMAGE_ID
            and isolation['worker_sha256'] == sha256(WORKER.encode()).hexdigest(), 'ISOLATION_RUNTIME_CHANGED')
    sources = source_hashes()
    require(sources['semantic_isolation.py'] == isolation['source_sha256']
            == '6abf663af6ed4a82003ec9b7454ad78eda7720cda478387de7e6d14a1813c49c'
            and sources['semantic_episode.py'] == 'b6edbb616d2c13a79ab238e921b24c6350ca235ce77876e806aa6c01d46d4706'
            and sources['semantic_bank.py'] == 'a7c3df88dc638102710dfb8d4d773fce9f58528e8d74f6c07d2bcfc3eb74843a',
            'QUALIFIED_SEMANTIC_SOURCE_CHANGED')
    ids = set()
    carried = RESERVATION  # earlier unresolved G4.6 request, preserved
    prior = {}
    for (name, tree, expected_spent, unknown, count, settled), root in zip(ARCHIVES, roots, strict=True):
        require(tree_digest(root) == tree, 'HISTORICAL_TREE_MISMATCH')
        spent, pending, calls, new_ids = receipt_totals(root)
        require((spent, pending, calls, len(new_ids)) == (expected_spent, unknown*RESERVATION, count, settled)
                and not ids.intersection(new_ids), 'HISTORICAL_RECEIPTS_MISMATCH')
        carried += pending
        ids.update(new_ids)
        prior[name] = {'tree_sha256': tree, 'settled_usd': str(spent), 'unresolved_usd': str(pending),
                       'calls': calls, 'settled_ids': len(new_ids)}
    require(carried == Decimal('2.5657344') and len(ids) == 1345, 'CARRY_MISMATCH')
    prior['carried_unresolved_usd'] = str(carried)
    prior['known_response_ids'] = len(ids)
    rng = Random(SEED)
    blocks = [(case, rep) for case in sorted(SCENARIOS) for rep in (1, 2)]
    rng.shuffle(blocks)
    slots = []
    for case, rep in blocks:
        arms = list(ARMS)
        rng.shuffle(arms)
        ep = Episode(case, IMAGE_ID)
        slots.extend({'case': case, 'repetition': rep, 'arm': arm, 'mode': ep.mode,
                      'initial_source_sha256': ep.initial_sha256, 'initial_request_sha256': request_hash([], arm)}
                     for arm in arms)
    plan = {'version': VERSION, 'source_sha256': sources, 'episode_report_sha256': EPISODE_REPORT,
            'image_id': IMAGE_ID, 'worker_sha256': isolation['worker_sha256'], 'prior': prior,
            'model': MODEL, 'protocol': SEMANTIC_PROTOCOL, 'seed': SEED, 'slots': slots,
            'action_budget': BUDGET, 'public_test_limit': TEST_LIMIT,
            'correction_limit': 1, 'cap_usd': str(CAP)}
    return plan, ids, report


def run_slot(slot, ordinal, meter, request, image):
    ep = Episode(slot['case'], image)
    require(ep.initial_sha256 == slot['initial_source_sha256'], 'INITIAL_SOURCE_MISMATCH')
    require(request_hash([], slot['arm']) == slot['initial_request_sha256'], 'INITIAL_REQUEST_MISMATCH')
    corrections = 0
    status = 'action_limit'
    invalid = False
    verification = None
    start = monotonic()

    def decide(correction=None, allow=False):
        return meter.decide(payload_for(SEMANTIC_PROTOCOL, messages(ep.history, slot['arm'], correction)),
                            request, allow_missing_correction=allow)
    try:
        while ep.terminal == 'active' and ep.remaining:
            if monotonic()-start >= 1800:
                raise ProviderError('WALL_ADMISSION_LIMIT')
            try:
                action = decide(allow=corrections == 0)
            except NativeShapeError as exc:
                if corrections:
                    raise
                corrections += 1
                if exc.action:
                    correction = (f'Previous {exc.action} call was rejected before execution. '
                                  f'Missing fields: {", ".join(exc.missing) or "none"}. '
                                  f'Unexpected fields: {", ".join(exc.extra) or "none"}. '
                                  'Call the same function with exactly its required arguments using public evidence.')
                else:
                    correction = ('Previous response was rejected before execution because it did not contain exactly one '
                                  'function call. Choose exactly one next function call using public evidence.')
                if monotonic()-start >= 1800:
                    raise ProviderError('WALL_ADMISSION_LIMIT')
                action = decide(correction)
                if exc.action and action['name'] != exc.action:
                    raise ProviderError('CORRECTION_ACTION_MISMATCH')
            if monotonic()-start >= 1800:
                raise ProviderError('WALL_ADMISSION_LIMIT')
            before = ep.remaining
            observation = ep.act(action)
            require(observation['remaining'] == before-1, 'ACTION_ACCOUNTING_MISMATCH')
            meter.record_step(ep.history[-1])
        status = ep.terminal
        verification = ep.verify()
    except ProviderError as exc:
        status = str(exc)
        invalid = status not in BEHAVIORAL or bool(meter.pending)
    except (IsolationError, OSError, TimeoutExpired, ValueError, TypeError, KeyError, RecursionError):
        status = 'LOCAL_EXECUTION_UNCERTAIN'
        invalid = True
    stats = meter.summary()
    rows = [strict_json(line) for line in meter.path.read_bytes().splitlines()]
    reservations = [r for r in rows if r['type'] == 'reserved']
    require(not reservations or reservations[0]['request_sha256'] == slot['initial_request_sha256'],
            'METERED_REQUEST_MISMATCH')
    settled = [r for r in rows if r['type'] == 'settled']
    return {**slot, 'ordinal': ordinal, 'status': status, 'infra_invalid': invalid,
            'valid': bool(verification and verification['valid'] and not invalid), 'verification': verification,
            'history': ep.history, 'remaining': ep.remaining, 'actions': len(ep.history),
            'final_source_sha256': sha256(ep.source.encode()).hexdigest(),
            'correction_attempts': corrections, **stats,
            'calls_sha256': file_hash(meter.path),
            'prompt_tokens': sum(r['usage']['prompt_tokens'] for r in settled),
            'completion_tokens': sum(r['usage']['completion_tokens'] for r in settled),
            'cached_tokens': sum(r['usage']['cached_tokens'] for r in settled),
            'latency_ms': round(sum(r['latency_ms'] for r in settled), 3)}


def campaign(plan, ids, output, request, *, live=False, marker=None, fixture=None):
    require(not output.exists() and ((live and marker is not None and not marker.exists() and fixture is None)
            or (not live and marker is None and fixture is not None)), 'CAMPAIGN_ALREADY_STARTED_OR_INVALID_MODE')
    setup = {'version': VERSION, 'live': live, 'plan': plan, 'output': str(output.resolve())}
    if live:
        write(marker, setup)
    output.mkdir(parents=True, exist_ok=False)
    write(output/'setup.json', setup)
    carry = Decimal(plan['prior']['carried_unresolved_usd'])
    spent = pending = Decimal(0)
    calls = 0
    old_ids = set(ids)
    shared_ids = set(ids)
    records = []
    stop = None
    try:
        for ordinal, slot in enumerate(plan['slots'], 1):
            available = CAP-carry-spent-pending
            require(available >= RESERVATION, 'CAMPAIGN_RESERVATION_LIMIT')
            meter = Meter(output/f'slot-{ordinal:03d}', min(Decimal('1.50'), available), BUDGET+1,
                          protocol=SEMANTIC_PROTOCOL, response_ids=shared_ids)
            if fixture is not None:
                fixture.begin(slot)
            row = run_slot(slot, ordinal, meter, request, plan['image_id'])
            write(meter.path.parent/'result.json', row)
            records.append(row)
            spent += meter.spent
            pending += meter.pending
            calls += meter.calls
            # No transport retry or resume. Preserve the original fail-closed policy.
            if row['infra_invalid']:
                stop = row['status']
                break
    except (ProviderError, OSError, ValueError, TypeError, KeyError, IsolationError, TimeoutExpired) as exc:
        stop = str(exc) if isinstance(exc, ProviderError) else 'LOCAL_CAMPAIGN_FAILURE'
    reconciled = False
    try:
        actual_spent, actual_pending, actual_calls, new_ids = receipt_totals(output)
        reconciled = ((actual_spent, actual_pending, actual_calls) == (spent, pending, calls)
                      and not old_ids.intersection(new_ids) and shared_ids == old_ids | new_ids
                      and len(new_ids) == calls-int(pending/RESERVATION))
        spent, pending, calls = actual_spent, actual_pending, actual_calls
    except (ProviderError, OSError, ValueError, TypeError, KeyError, RecursionError):
        pass
    if not reconciled and stop is None:
        stop = 'RECEIPTS_NOT_RECONCILED'
    seen = {r['ordinal'] for r in records}
    incomplete = [n for n in range(1, len(plan['slots'])+1)
                  if n not in seen and (output/f'slot-{n:03d}').exists()]
    unattempted = [n for n in range(1, len(plan['slots'])+1) if n not in seen and n not in incomplete]
    summary = {**summarize(plan, records), 'live': live, 'version': VERSION, 'stop': stop,
               'schedule_exhausted': len(records) == len(plan['slots']),
               'complete': len(records) == len(plan['slots']) and reconciled and stop is None
                           and not any(r['infra_invalid'] for r in records),
               'accounting_reconciled': reconciled, 'calls_reserved': calls,
               'estimated_usd': str(spent), 'unresolved_reserved_usd': str(pending),
               'total_exposure_usd': str(carry+spent+pending), 'cap_usd': str(CAP),
               'incomplete_ordinals': incomplete, 'unattempted_ordinals': unattempted,
               'infra_invalid_ordinals': [r['ordinal'] for r in records if r['infra_invalid']]}
    write(output/'summary.json', summary)
    return summary


class Fixture:
    def __init__(self, report, *, transport=False):
        self.report = report
        self.transport = transport
        self.calls = 0

    def begin(self, slot):
        self.slot = slot
        self.actions = [e['action'] for e in self.report['witnesses'][slot['case']]['history']]
        self.index = 0
        self.corrected = False

    def __call__(self, payload):
        self.calls += 1
        if self.transport:
            raise ProviderError('TRANSPORT_UNCERTAIN')
        public = strict_json(payload['messages'][1]['content'])
        require(payload == payload_for(SEMANTIC_PROTOCOL, payload['messages']), 'FIXTURE_PROTOCOL')
        require([r['action'] for r in public['history']] == self.actions[:self.index], 'FIXTURE_HISTORY')
        base = strict_json(messages(public['history'], self.slot['arm'])[1]['content'])
        require(public['instruction'].startswith(base['instruction']), 'FIXTURE_TREATMENT')
        action = self.actions[self.index]
        args = {k: v for k, v in action.items() if k != 'name'}
        if self.slot['case'] == 'SR-01' and action['name'] == 'edit' and not self.corrected:
            args.pop('source')
            self.corrected = True
        else:
            if self.slot['case'] == 'SR-01' and action['name'] == 'edit':
                require('Previous edit call was rejected' in public['instruction'], 'FIXTURE_CORRECTION_MISSING')
            self.index += 1
        return {'id': f'g410-fixture-{self.calls}', 'model': MODEL,
                'choices': [{'finish_reason': 'tool_calls', 'message': {'role': 'assistant', 'content': None,
                 'reasoning_content': 'G410_PRIVATE_REASONING_SENTINEL',
                 'tool_calls': [{'type': 'function', 'id': f'g410-tool-{self.calls}',
                                 'function': {'name': action['name'], 'arguments': canonical(args)}}]}}],
                'usage': {'prompt_tokens': 1000, 'completion_tokens': 500, 'total_tokens': 1500}}


def qualify(episode_report, roots, output):
    plan, ids, report = prepare(episode_report, roots)
    output.mkdir(parents=True, exist_ok=False)
    write(output/'plan.json', plan)
    provider = qualify_provider(output/'provider-regression')
    counts = Counter((s['case'], s['arm']) for s in plan['slots'])
    checks = {'original_provider_regression': provider['valid'] and len(provider['checks']) == 104,
              'qualified_runtime_and_historical_receipts': True,
              'balanced_schedule': len(plan['slots']) == 30 and len(counts) == 15 and set(counts.values()) == {2}}
    prompts = [strict_json(messages([], arm)[1]['content']) for arm in ARMS]
    checks['matched_public_context'] = all({k: v for k, v in p.items() if k != 'instruction'} ==
                                          {k: v for k, v in prompts[0].items() if k != 'instruction'} for p in prompts)
    fixture_plan = {**plan, 'slots': [next(s for s in plan['slots'] if s['case'] == case and s['arm'] == arm)
                                    for case, arm in zip(sorted(SCENARIOS), ('accounting','reflection','baseline','baseline','accounting'))]}
    fake = Fixture(report)
    summary = campaign(fixture_plan, ids, output/'fixture', fake, fixture=fake)
    checks['five_fixture_episodes_pass'] = summary['complete'] and summary['verified'] == 5
    checks['fake_receipts_reconciled'] = summary['accounting_reconciled'] and summary['calls_reserved'] == fake.calls
    rows = [load(p) for p in (output/'fixture').glob('slot-*/result.json')]
    corrected = [r for r in rows if r['correction_attempts']]
    checks['one_bounded_shape_correction'] = (len(corrected) == 1 and corrected[0]['case'] == 'SR-01'
                                            and corrected[0]['calls_reserved'] == corrected[0]['actions']+1
                                            and corrected[0]['valid'])
    broken = Fixture(report, transport=True)
    stopped = campaign(fixture_plan, ids, output/'transport-stop', broken, fixture=broken)
    checks['uncertain_transport_stops_without_retry'] = (
        stopped['stop'] == 'TRANSPORT_UNCERTAIN' and stopped['recorded'] == 1
        and stopped['infrastructure_invalid'] == 1 and stopped['unattempted_ordinals'] == [2,3,4,5]
        and stopped['accounting_reconciled'] and Decimal(stopped['unresolved_reserved_usd']) == RESERVATION
        and broken.calls == 1)
    checks['private_reasoning_not_persisted'] = all('G410_PRIVATE_REASONING_SENTINEL' not in p.read_text(encoding='utf-8')
                                                  for p in (output/'fixture').rglob('*.json*'))
    checks['qualified_inputs_preserved'] = all(tree_digest(root) == row[1] for root,row in zip(roots,ARCHIVES))
    result = {'version': VERSION, 'valid': all(checks.values()), 'checks': checks,
              'source_sha256': source_hashes(), 'plan_sha256': file_hash(output/'plan.json'),
              'episode_report_sha256': EPISODE_REPORT, 'fixture_calls': fake.calls,
              'live_model_calls': 0, 'actual_spend_usd': '0'}
    write(output/'report.json', result)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase', choices=('qualify','run'))
    for name in ('episode-report','g47','g48','g49','output'):
        p.add_argument('--'+name, type=Path, required=True)
    p.add_argument('--qualification', type=Path)
    p.add_argument('--confirm-credit-only', action='store_true')
    p.add_argument('--max-usd')
    a = p.parse_args()
    roots = (a.g47,a.g48,a.g49)
    try:
        require(not a.output.exists() and not any(a.output.resolve().is_relative_to(r.resolve()) for r in roots),
                'OUTPUT_NOT_FRESH')
        if a.phase == 'qualify':
            require(not a.qualification and not a.confirm_credit_only and not a.max_usd, 'OFFLINE_ONLY')
            result = qualify(a.episode_report, roots, a.output)
            print(canonical(result))
            return 0 if result['valid'] else 2
        require(a.qualification is not None and a.confirm_credit_only and a.max_usd == '5.00',
                'EXPLICIT_LIVE_AUTHORIZATION_REQUIRED')
        marker = a.g49.parent/MARKER
        require(not marker.exists() and not a.output.resolve().is_relative_to(a.qualification.resolve()),
                'CAMPAIGN_ALREADY_STARTED_OR_OUTPUT_INSIDE_QUALIFICATION')
        report = load(a.qualification/'report.json')
        require(report['version'] == VERSION and report['valid'] and len(report['checks']) == 10
                and all(report['checks'].values()) and report['source_sha256'] == source_hashes()
                and report['live_model_calls'] == 0 and report['episode_report_sha256'] == EPISODE_REPORT
                and report['plan_sha256'] == file_hash(a.qualification/'plan.json'), 'QUALIFICATION_INVALID')
        plan, ids, _ = prepare(a.episode_report, roots)
        require(plan == load(a.qualification/'plan.json'), 'QUALIFIED_PLAN_CHANGED')
        provider = SubQ(os.getenv('SUBQ_API_KEY',''))
        require(provider.discover()['status'] == 'available', 'MODEL_NOT_LISTED')
        result = campaign(plan, ids, a.output, provider.complete, live=True, marker=marker)
        print(canonical(result))
        return 0 if result['complete'] else 2
    except (ProviderError, IsolationError, OSError, TimeoutExpired, ValueError, TypeError, KeyError, RecursionError) as exc:
        print(canonical({'status': 'blocked', 'error': str(exc) if isinstance(exc, (ProviderError, IsolationError))
                         else 'LOCAL_QUALIFICATION_OR_CAMPAIGN_FAILURE'}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
