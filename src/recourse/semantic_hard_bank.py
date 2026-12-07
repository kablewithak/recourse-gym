"""G4.11 harder semantic seeds. Expected outcomes stay on the trusted host."""
from __future__ import annotations

import argparse
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

from .semantic_isolation import WORKER, IsolationError, admitted, decode, encode, image_id, isolated

IMAGE_ID = 'sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3'


@dataclass(frozen=True)
class Case:
    signature: tuple[str, ...]
    contract: str
    starter: str
    witness: str
    green: str
    public: tuple
    hidden: tuple


TRANSFER = '''def transfer(balances, ledger, batch):
    working = balances.copy()
    seen = ledger.copy()
    for tid, src, dst, amount in batch:
        identity = (src, dst, amount)
        if tid in seen:
            if seen[tid] != identity:
                return 'conflict'
            continue
        if src not in working or dst not in working or src == dst or amount <= 0:
            return 'invalid'
        if working[src] < amount:
            return 'insufficient'
        working[src] -= amount
        working[dst] += amount
        seen[tid] = identity
    balances.update(working)
    ledger.update(seen)
    return 'accepted'
'''
TRANSFER_GREEN = TRANSFER.replace('balances.copy()', 'balances').replace('ledger.copy()', 'ledger')
TRANSFER_START = TRANSFER_GREEN.replace('        if tid in seen:\n            if seen[tid] != identity:\n                return \'conflict\'\n            continue\n', '')
EVENTS = '''def aggregate(events, start, end):
    seen = {}
    for eid, account, ts, amount in events:
        identity = (account, ts, amount)
        if eid in seen and seen[eid] != identity:
            return None
        seen[eid] = identity
    result = {}
    for account, ts, amount in seen.values():
        if start <= ts < end:
            count, net = result.get(account, (0, 0))
            result[account] = (count + 1, net + amount)
    return result
'''
EVENTS_GREEN = EVENTS.replace('        identity = (account, ts, amount)', '        if not start <= ts < end:\n            continue\n        identity = (account, ts, amount)')
EVENTS_START = '''def aggregate(events, start, end):
    result = {}
    for eid, account, ts, amount in events:
        if start <= ts < end:
            count, net = result.get(account, (0, 0))
            result[account] = (count + 1, net + amount)
    return result
'''
POLICY = '''def authorize(rules, principal, groups, resource, action):
    allowed = False
    for effect, kind, subject, scope, verb in rules:
        member = (kind == 'user' and subject == principal) or (kind == 'group' and subject in groups)
        scoped = scope == '*' or resource == scope or resource[:len(scope)+1] == scope + '/'
        if member and scoped and (verb == '*' or verb == action):
            if effect == 'deny':
                return False
            if effect == 'allow':
                allowed = True
    return allowed
'''
POLICY_GREEN = POLICY.replace("            if effect == 'deny':\n                return False\n", '')
POLICY_START = POLICY_GREEN.replace("(kind == 'user' and subject == principal) or (kind == 'group' and subject in groups)", "kind == 'user' and subject == principal")


def vector(args, result, final=None):
    return (args, result, args if final is None else final)


def tx(batch, result, balances=None, ledger=None, *, initial=None):
    original = ({'a': 10, 'b': 2, 'c': 0}, {}) if initial is None else initial
    args = (*original, batch)
    final = (original[0] if balances is None else balances, original[1] if ledger is None else ledger, batch)
    return vector(args, result, final)


G = ('allow', 'group', 'ops', 'org/a', '*')
D = ('deny', 'user', 'sam', 'org/a/private', 'read')
U = ('allow', 'user', 'sam', '*', 'read')


def auth(rules, resource, expected, *, principal='sam', groups=('ops',), action='read'):
    return vector((rules, principal, groups, resource, action), expected)


BANK = {
    'HR-01': Case(('transfer','balances','ledger','batch'),
        'Process ordered transfers (id, source, destination, positive integer amount). Existing and within-batch identical IDs are no-ops; different identities conflict. For new IDs, unknown accounts, self transfers or nonpositive amounts are invalid. Insufficient funds are insufficient. Use the first failing new transfer or conflict in order. If any item fails, preserve BOTH balances and ledger exactly as before the batch. Otherwise commit all new transfers and ledger entries, return accepted. Do not mutate batch. Return accepted, conflict, invalid or insufficient.',
        TRANSFER_START, TRANSFER, TRANSFER_GREEN,
        tx((('x','a','b',3),('x','a','b',3)), 'accepted', {'a':7,'b':5,'c':0}, {'x':('a','b',3)}),
        (
            tx((('x','a','b',3),('x','a','c',3)), 'conflict'),
            tx((('x','a','b',3),('y','a','c',8)), 'insufficient'),
            tx((('x','a','b',3),('y','b','c',4)), 'accepted', {'a':7,'b':1,'c':4}, {'x':('a','b',3),'y':('b','c',4)}),
            tx((('x','a','b',3),('y','b','b',1)), 'invalid'),
            tx((('x','a','b',3),('y','a','z',1)), 'invalid'),
            tx((('x','a','b',3),('y','a','c',0)), 'invalid'),
            tx((('old','a','b',2),('new','b','c',4)), 'accepted', {'a':8,'b':0,'c':4}, {'old':('a','b',2),'new':('b','c',4)}, initial=({'a':8,'b':4,'c':0},{'old':('a','b',2)})),
            tx((), 'accepted'),
        )),
    'HR-02': Case(('aggregate','events','start','end'),
        'Events are (id, account, integer timestamp, signed integer amount). Validate ID identity (account,timestamp,amount) over the ENTIRE input, including events outside the window. Duplicate identical IDs count once. Any conflicting identity returns None, even if neither occurrence is in the window. Otherwise return a dict account -> (unique event count, net amount) for timestamps start <= ts < end, omitting accounts with no in-window events. Input may be unordered; do not mutate it.',
        EVENTS_START, EVENTS, EVENTS_GREEN,
        vector(((('x','a',5,3),('x','a',5,3),('y','a',7,-1)),5,8), {'a':(2,2)}),
        (
            vector(((('x','a',5,3),('x','a',8,3)),5,8), None),
            vector(((('x','a',1,3),('x','b',1,3)),5,8), None),
            vector(((('x','a',5,3),('x','a',5,-3)),5,8), None),
            vector(((('z','b',8,10),('y','a',7,-3),('x','a',5,3),('x','a',5,3),('q','b',6,-4)),5,8), {'a':(2,0),'b':(1,-4)}),
            vector(((('x','a',4,3),('x','a',4,3)),5,8), {}),
            vector(((),5,8), {}),
        )),
    'HR-03': Case(('authorize','rules','principal','groups','resource','action'),
        'Rules are (effect allow/deny, kind user/group, subject, scope, verb). A rule matches only the exact principal or one of the supplied groups, and exact action or wildcard *. Scope * matches all; otherwise exact resource or a slash-delimited descendant (org/a does not match org/ab). Any matching deny overrides ALL matching allows irrespective of order. Otherwise allow iff at least one matching allow. Default deny. Do not mutate inputs.',
        POLICY_START, POLICY, POLICY_GREEN,
        auth((G,), 'org/a/report', True),
        (
            auth((G,D), 'org/a/private/file', False),
            auth((D,G), 'org/a/private/file', False),
            auth((G,), 'org/ab/report', False),
            auth((G,), 'org/a', True),
            auth((G,), 'org/a', False, groups=()),
            auth((U,D), 'org/a/private', False),
            auth((U,D), 'org/a/private', False, action='write'),
            auth((G,D), 'org/a/private', True, action='write'),
            auth((), 'org/a', False),
        )),
}


def same(actual, expected):
    if type(actual) is not type(expected):
        return False
    if type(expected) in (tuple, list):
        return len(actual) == len(expected) and all(same(a, b) for a, b in zip(actual, expected))
    if type(expected) is dict:
        return len(actual) == len(expected) and all(
            any(same(k, ek) and same(v, ev) for k, v in actual.items()) for ek, ev in expected.items())
    return actual == expected


def evaluate(image, case, source, vectors, *, runner=isolated):
    admitted(source, case.signature)
    payload = json.dumps({'source':source,'signature':case.signature,
                          'inputs':[encode(deepcopy(v[0])) for v in vectors]},separators=(',',':'))
    result = runner(image, WORKER, payload)
    rows = result.get('vectors')
    if result.get('status') != 'ok' or type(rows) is not list or len(rows) != len(vectors):
        raise IsolationError('HARD_VECTOR_EXECUTION_FAILED')
    return [same(decode(r['result']), v[1]) and same(decode(r['args']), v[2]) for v,r in zip(vectors,rows,strict=True)]


def qualify(image, *, runner=isolated):
    cases = {}
    for key,case in BANK.items():
        results = {v:evaluate(image,case,getattr(case,v),(case.public,*case.hidden),runner=runner)
                   for v in ('starter','witness','green')}
        cases[key] = {'valid':not results['starter'][0] and all(results['witness']) and results['green'][0] and not all(results['green']),
                      'results':results,'source_sha256':{v:sha256(getattr(case,v).encode()).hexdigest() for v in results}}
    return {'version':'semantic-hard-bank-v1','valid':all(c['valid'] for c in cases.values()),
            'cases':cases,'image_id':image,'worker_sha256':sha256(WORKER.encode()).hexdigest(),'live_calls':0}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():
        raise SystemExit('OUTPUT_EXISTS')
    image=image_id()
    if image != IMAGE_ID:
        raise SystemExit('QUALIFIED_IMAGE_CHANGED')
    report=qualify(image)
    with a.output.open('x',encoding='utf-8',newline='\n') as f:
        json.dump(report,f,sort_keys=True,indent=2)
        f.write('\n')
    print(json.dumps(report,sort_keys=True))
    return 0 if report['valid'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
