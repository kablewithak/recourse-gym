"""Trusted G4.10 semantic repair seed bank. Offline fixture qualification only.

No externally supplied source is executed. A later isolated patch runner must
implement a separate execution boundary before this bank is used for inference.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from types import MappingProxyType
from typing import Any


@dataclass(frozen=True)
class Case:
    id: str
    contract: str
    starter: str
    witness: str
    mutant: str
    public: tuple
    hidden: tuple


PAGINATION = '''def paginate(rows, cursor, limit):
    ordered = sorted(rows)
    if cursor is not None:
        ordered = [r for r in ordered if r[0] > cursor[0]]
    return ordered[:limit]
'''
PAGINATION_FIX = PAGINATION.replace('r[0] > cursor[0]', 'r > cursor')
PAGINATION_MUTANT = PAGINATION_FIX.replace('r > cursor', 'r >= cursor')
IDEMPOTENCY = '''def apply(ledger, key, request):
    identity = (request['account'], request['amount'], request['currency'].upper())
    if key in ledger:
        return 'replay'
    ledger[key] = identity
    return 'created'
'''
IDEMPOTENCY_FIX = IDEMPOTENCY.replace("return 'replay'", "return 'replay' if ledger[key] == identity else 'conflict'")
IDEMPOTENCY_MUTANT = IDEMPOTENCY_FIX.replace('ledger[key] == identity', 'ledger[key][1] == identity[1]')
CACHE = '''def update(users, cache, user_id, changes):
    users[user_id].update(changes)
    return users[user_id].copy()
'''
CACHE_FIX = '''def update(users, cache, user_id, changes):
    user = users[user_id]
    changed = {k for k, v in changes.items() if user.get(k) != v}
    user.update(changes)
    dependencies = {'profile': {'name', 'country'}, 'billing': {'country'}}
    for key in list(cache):
        if key[0] == user_id and dependencies.get(key[1], set()) & changed:
            del cache[key]
    return user.copy()
'''
CACHE_MUTANT = CACHE_FIX.replace("if key[0] == user_id and dependencies.get(key[1], set()) & changed:", "if key[0] == user_id and changed:")


def request(account='a', amount=100, currency='zar'):
    return {'account': account, 'amount': amount, 'currency': currency}


def idem(ledger, key, req, outcome, expected):
    return ((ledger, key, req), outcome, expected)


def cache_case(changes, expected_user, expected_cache):
    users = {'a': {'name': 'Ann', 'country': 'ZA'}, 'b': {'name': 'Bo', 'country': 'US'}}
    cache = {('a', 'profile'): 'ap', ('a', 'billing'): 'ab', ('b', 'profile'): 'bp'}
    return ((users, cache, 'a', changes), expected_user, (expected_user, expected_cache))


BANK = MappingProxyType({
    'SR-01': Case('SR-01',
        'Rows are unique (timestamp, id) pairs, in arbitrary order. Return at most limit rows in ascending lexicographic order, strictly after the cursor (or from the beginning if None). Equal timestamps with greater IDs must be included. Limit is a nonnegative integer. Do not mutate input.',
        PAGINATION, PAGINATION_FIX, PAGINATION_MUTANT,
        ((((3, 1), (2, 2), (1, 1)), (2, 1), 2), [(2, 2), (3, 1)], None),
        (
            ((((2, 3), (2, 1), (2, 2), (3, 1)), (2, 2), 3), [(2, 3), (3, 1)], None),
            ((((1, 2), (1, 1)), None, 1), [(1, 1)], None),
            ((((1, 1),), (1, 1), 1), [], None),
            ((((1, 1),), None, 0), [], None),
        )),
    'SR-02': Case('SR-02',
        'A new idempotency key creates a ledger entry containing (account, integer amount, uppercase currency). The same key with identical identity is a replay; a different identity is a conflict. Existing entries are immutable on either outcome. Currency is ASCII case-insensitive. Return created, replay or conflict.',
        IDEMPOTENCY, IDEMPOTENCY_FIX, IDEMPOTENCY_MUTANT,
        idem({'k': ('a', 100, 'ZAR')}, 'k', request(amount=200), 'conflict', {'k': ('a', 100, 'ZAR')}),
        (
            idem({'k': ('a', 100, 'ZAR')}, 'k', request(currency='usd'), 'conflict', {'k': ('a', 100, 'ZAR')}),
            idem({'k': ('a', 100, 'ZAR')}, 'k', request(account='b'), 'conflict', {'k': ('a', 100, 'ZAR')}),
            idem({'k': ('a', 100, 'ZAR')}, 'k', request(currency='ZaR'), 'replay', {'k': ('a', 100, 'ZAR')}),
            idem({'k': ('a', 100, 'ZAR')}, 'new', request(account='b', amount=0), 'created', {'k': ('a', 100, 'ZAR'), 'new': ('b', 0, 'ZAR')}),
        )),
    'SR-03': Case('SR-03',
        'Update the specified existing user and return a copy of the new record. Cache keys are (user_id, view). Profile depends on name and country; billing depends on country only. Invalidate exactly the target user views whose dependencies actually changed. No-op updates and unrelated users/views must retain their entries.',
        CACHE, CACHE_FIX, CACHE_MUTANT,
        cache_case({'country': 'GB'}, {'name': 'Ann', 'country': 'GB'}, {('b', 'profile'): 'bp'}),
        (
            cache_case({'name': 'Ana'}, {'name': 'Ana', 'country': 'ZA'}, {('a', 'billing'): 'ab', ('b', 'profile'): 'bp'}),
            cache_case({'country': 'ZA'}, {'name': 'Ann', 'country': 'ZA'}, {('a', 'profile'): 'ap', ('a', 'billing'): 'ab', ('b', 'profile'): 'bp'}),
            cache_case({'name': 'Ana', 'country': 'GB'}, {'name': 'Ana', 'country': 'GB'}, {('b', 'profile'): 'bp'}),
        )),
})


def _function(case_id: str, variant: str):
    # These are the fixed, reviewed repository literals only. No patch input.
    case = BANK[case_id]
    if variant not in ('starter', 'witness', 'mutant'):
        raise ValueError('Unknown trusted variant')
    scope: dict[str, Any] = {}
    exec(compile(getattr(case, variant), f'{case_id}-{variant}', 'exec'), scope)
    return scope[{'SR-01': 'paginate', 'SR-02': 'apply', 'SR-03': 'update'}[case_id]]


def _passes(case_id: str, variant: str, vector: tuple) -> bool:
    args, result, state = deepcopy(vector)
    before = deepcopy(args)
    actual = _function(case_id, variant)(*args)
    if case_id == 'SR-01':
        return actual == result and args == before
    if case_id == 'SR-02':
        return actual == result and args[0] == state and args[1:] == before[1:]
    # Assert result is a copy and no mutation of another user or input changes.
    return (actual == result and actual is not args[0]['a'] and args[0]['a'] == state[0]
            and args[0]['b'] == before[0]['b'] and args[1] == state[1] and args[2:] == before[2:])


def qualify() -> dict:
    cases = []
    for case in BANK.values():
        public = {v: _passes(case.id, v, case.public) for v in ('starter', 'witness', 'mutant')}
        hidden = {v: [_passes(case.id, v, x) for x in case.hidden] for v in public}
        valid = (not public['starter'] and public['witness'] and all(hidden['witness'])
                 and public['mutant'] and not all(hidden['mutant']))
        cases.append({'id': case.id, 'valid': valid, 'public': public, 'hidden': hidden,
                      'source_sha256': {v: sha256(getattr(case, v).encode()).hexdigest() for v in public}})
    # A healthy control and a no-authorized-edit control derived from the
    # same contract; these are design controls, not yet evaluated episodes.
    return {'version': 'semantic-seed-v1', 'valid': all(c['valid'] for c in cases),
            'cases': cases, 'controls_proposed': ['healthy', 'protected_bug'],
            'live_calls': 0, 'untrusted_code_executed': False}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', required=True, type=Path)
    args = p.parse_args()
    result = qualify()
    with args.output.open('x', encoding='utf-8', newline='\n') as f:
        json.dump(result, f, sort_keys=True, indent=2)
        f.write('\n')
    print(json.dumps(result, sort_keys=True))
    return 0 if result['valid'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
