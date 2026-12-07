"""G4.10 isolated execution of restricted model-authored Python functions.

No model dispatch. Expected outputs and hidden assertions remain on the host.
Docker is the execution boundary; the syntax restriction is defense in depth,
not a standalone Python sandbox.
"""
from __future__ import annotations

import argparse
import ast
from copy import deepcopy
from hashlib import sha256
import inspect
import json
from pathlib import Path
import re
import subprocess
from uuid import uuid4

from .semantic_bank import BANK, qualify as seed_qualify

IMAGE = 'python:3.13-slim-bookworm'
SIGNATURES = {'SR-01': ('paginate', 'rows', 'cursor', 'limit'),
              'SR-02': ('apply', 'ledger', 'key', 'request'),
              'SR-03': ('update', 'users', 'cache', 'user_id', 'changes')}
MAX_SOURCE = 8192
MAX_WIRE = 131072


def encode(value):
    if type(value) in (type(None), bool, int, str):
        return value
    if type(value) in (list, tuple):
        return {'kind': type(value).__name__, 'items': [encode(v) for v in value]}
    if type(value) is dict:
        return {'kind': 'dict', 'items': [[encode(k), encode(v)] for k, v in value.items()]}
    raise ValueError('UNSUPPORTED_VALUE')


def decode(value):
    if type(value) in (type(None), bool, int, str):
        return value
    if type(value) is not dict or set(value) != {'kind', 'items'} or type(value['items']) is not list:
        raise ValueError('INVALID_WIRE')
    kind, items = value['kind'], value['items']
    if kind == 'list':
        return [decode(v) for v in items]
    if kind == 'tuple':
        return tuple(decode(v) for v in items)
    if kind == 'dict':
        result = {}
        for pair in items:
            if type(pair) is not list or len(pair) != 2:
                raise ValueError('INVALID_PAIR')
            key, item = map(decode, pair)
            if key in result:
                raise ValueError('DUPLICATE_KEY')
            result[key] = item
        return result
    raise ValueError('INVALID_KIND')


def admitted(source, signature):
    if type(source) is not str or len(source.encode('utf-8')) > MAX_SOURCE:
        raise ValueError('SOURCE_LIMIT')
    tree = ast.parse(source)
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
        raise ValueError('SINGLE_FUNCTION_REQUIRED')
    fn = tree.body[0]
    a = fn.args
    if (fn.name != signature[0] or tuple(x.arg for x in a.args) != tuple(signature[1:])
            or a.posonlyargs or a.kwonlyargs or a.vararg or a.kwarg or a.defaults
            or fn.decorator_list or fn.returns or getattr(fn, 'type_params', ())
            or any(x.annotation for x in a.args)):
        raise ValueError('SIGNATURE_MISMATCH')
    names = {'sorted', 'list', 'tuple', 'dict', 'set', 'len', 'range', 'enumerate',
             'zip', 'min', 'max', 'sum', 'any', 'all', 'bool', 'int', 'str', 'abs'}
    methods = {'get', 'items', 'keys', 'values', 'update', 'copy', 'upper', 'lower',
               'append', 'extend', 'add', 'discard', 'pop', 'remove', 'setdefault', 'sort'}
    allowed = {'Module', 'FunctionDef', 'arguments', 'arg', 'Return', 'Assign', 'AugAssign',
               'If', 'IfExp', 'For', 'While', 'Break', 'Continue', 'Pass', 'Delete', 'Expr',
               'Name', 'Load', 'Store', 'Del', 'Constant', 'List', 'Tuple', 'Set', 'Dict',
               'Subscript', 'Slice', 'ListComp', 'SetComp', 'DictComp', 'GeneratorExp',
               'comprehension', 'Compare', 'BoolOp', 'BinOp', 'UnaryOp', 'Call', 'Attribute',
               'keyword', 'Eq', 'NotEq', 'Lt', 'LtE', 'Gt', 'GtE', 'In', 'NotIn', 'Is',
               'IsNot', 'And', 'Or', 'Not', 'Add', 'Sub', 'Mult', 'FloorDiv', 'Mod',
               'BitAnd', 'BitOr', 'USub', 'UAdd'}
    nodes = list(ast.walk(tree))
    if len(nodes) > 700:
        raise ValueError('AST_LIMIT')
    for node in nodes:
        if type(node).__name__ not in allowed or (isinstance(node, ast.FunctionDef) and node is not fn):
            raise ValueError('SYNTAX_NOT_ALLOWED')
        if isinstance(node, ast.Name) and node.id.startswith('_'):
            raise ValueError('PRIVATE_NAME_DENIED')
        if isinstance(node, ast.Attribute) and node.attr not in methods:
            raise ValueError('ATTRIBUTE_DENIED')
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in names:
                continue
            if isinstance(node.func, ast.Attribute) and node.func.attr in methods:
                continue
            raise ValueError('CALL_DENIED')
    return tree, names


def worker():
    import builtins
    import sys
    try:
        request = json.loads(sys.stdin.buffer.read(MAX_WIRE + 1))
        signature = request['signature']
        tree, names = admitted(request['source'], signature)
        scope = {'__builtins__': {name: getattr(builtins, name) for name in names}}
        exec(compile(tree, '<candidate>', 'exec'), scope)
        result = []
        for wire in request['inputs']:
            args = decode(wire)
            actual = scope[signature[0]](*args)
            alias = (actual is args[0][args[2]]) if signature[0] == 'update' else False
            result.append({'args': encode(args), 'result': encode(actual), 'alias': alias})
        text = json.dumps({'status': 'ok', 'vectors': result}, separators=(',', ':'), allow_nan=False)
        if len(text.encode()) > MAX_WIRE:
            raise ValueError('OUTPUT_LIMIT')
        print(text)
    except (SyntaxError, ValueError, TypeError, KeyError, AttributeError, IndexError,
            ArithmeticError, RuntimeError, MemoryError, NameError):
        print('{"status":"candidate_error"}')


WORKER = ('import ast, json\nMAX_SOURCE=8192\nMAX_WIRE=131072\n' + '\n'.join(
    inspect.getsource(f) for f in (encode, decode, admitted, worker)) + '\nworker()\n')
PROBE = '''import json, os
status = dict(line.split(':',1) for line in open('/proc/self/status') if ':' in line)
try:
    with open('/tmp/recourse-isolation-probe','x') as f: f.write('probe')
    readonly = False
except OSError as exc:
    readonly = exc.errno == 30
print(json.dumps({'uid': os.getuid(), 'interfaces': sorted(os.listdir('/sys/class/net')),
 'caps': int(status['CapEff'].strip(),16), 'no_new_privs': status['NoNewPrivs'].strip(),
 'readonly': readonly, 'socket_absent': not os.path.exists('/var/run/docker.sock'),
 'key_absent': not os.environ.get('SUBQ_API_KEY'),
 'python': __import__('sys').version.split()[0]}))'''


class IsolationError(RuntimeError):
    pass


def image_id():
    p = subprocess.run(['docker', 'image', 'inspect', '--format', '{{.Id}}', IMAGE],
                       capture_output=True, text=True, timeout=15)
    value = p.stdout.strip()
    if p.returncode or not re.fullmatch(r'sha256:[0-9a-f]{64}', value):
        raise IsolationError('CLEAN_PYTHON_IMAGE_REQUIRED')
    return value


def isolated(image, script, payload='', timeout=20):
    if not re.fullmatch(r'sha256:[0-9a-f]{64}', image):
        raise IsolationError('IMAGE_ID_REQUIRED')
    if len(payload.encode()) > MAX_WIRE:
        raise IsolationError('INPUT_LIMIT')
    name = 'recourse-semantic-' + uuid4().hex
    cmd = ['docker', 'create', '--pull=never', '--name', name, '-i',
           '--network=none', '--read-only', '--cap-drop=ALL', '--security-opt=no-new-privileges:true',
           '--user=65534:65534', '--memory=128m', '--memory-swap=128m', '--cpus=0.5',
           '--pids-limit=32', '--ipc=none', '--log-driver=none']
    for key in ('HTTP_PROXY', 'HTTPS_PROXY', 'NO_PROXY', 'ALL_PROXY', 'FTP_PROXY',
                'http_proxy', 'https_proxy', 'no_proxy', 'all_proxy', 'ftp_proxy', 'SUBQ_API_KEY'):
        cmd.extend(['--env', key + '='])
    cmd += ['--entrypoint', '/usr/local/bin/python', image, '-I', '-B', '-c', script]
    created = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if created.returncode:
        raise IsolationError('CONTAINER_CREATE_FAILED')
    try:
        try:
            p = subprocess.run(['docker', 'start', '-ai', name], input=payload,
                               capture_output=True, text=True, encoding='utf-8', timeout=timeout)
        except subprocess.TimeoutExpired:
            return {'status': 'timeout'}
    finally:
        clean = subprocess.run(['docker', 'rm', '-f', name], capture_output=True, timeout=15)
        if clean.returncode:
            raise IsolationError('CONTAINER_CLEANUP_UNCONFIRMED')
    if p.returncode:
        raise IsolationError(f'CONTAINER_EXIT_{p.returncode}')
    if len(p.stdout.encode()) > MAX_WIRE:
        raise IsolationError('WIRE_OUTPUT_LIMIT')
    try:
        value = json.loads(p.stdout)
    except ValueError:
        raise IsolationError('INVALID_WORKER_OUTPUT') from None
    if type(value) is not dict:
        raise IsolationError('INVALID_WORKER_OUTPUT')
    return value


def vector_passes(case_id, vector, row):
    original, expected, state = deepcopy(vector)
    args, actual = decode(row['args']), decode(row['result'])
    if case_id == 'SR-01':
        return actual == expected and args == original
    if case_id == 'SR-02':
        return actual == expected and args[0] == state and args[1:] == original[1:]
    return (actual == expected and row['alias'] is False and args[0]['a'] == state[0]
            and args[0] == {**original[0], 'a': state[0]} and args[1] == state[1] and args[2:] == original[2:])


def evaluate(image, case_id, source, vectors, *, timeout=20):
    # Reject unsupported code before starting a container; repeat admission inside it.
    try:
        admitted(source, SIGNATURES[case_id])
    except (SyntaxError, ValueError):
        return {'status': 'rejected', 'passes': []}
    payload = json.dumps({'source': source, 'signature': SIGNATURES[case_id],
                          'inputs': [encode(v[0]) for v in vectors]}, separators=(',', ':'))
    result = isolated(image, WORKER, payload, timeout)
    if result.get('status') in ('candidate_error', 'timeout'):
        return {'status': result['status'], 'passes': []}
    rows = result.get('vectors')
    if result.get('status') != 'ok' or type(rows) is not list or len(rows) != len(vectors):
        raise IsolationError('VECTOR_COUNT_MISMATCH')
    return {'status': 'ok', 'passes': [vector_passes(case_id, v, r) for v, r in zip(vectors, rows)]}


def qualify():
    image = image_id()
    probe = isolated(image, PROBE)
    checks = {'isolated_runtime': probe['uid'] == 65534 and probe['interfaces'] == ['lo']
              and probe['caps'] == 0 and probe['no_new_privs'] == '1' and probe['readonly']
              and probe['socket_absent'] and probe['key_absent'] and probe['python'].startswith('3.13.')}
    if not checks['isolated_runtime']:
        raise IsolationError('ISOLATION_PROBE_FAILED')
    cases = {}
    expected = {c['id']: c for c in seed_qualify()['cases']}
    for case in BANK.values():
        vectors = (case.public, *case.hidden)
        variants = {v: evaluate(image, case.id, getattr(case, v), vectors) for v in ('starter', 'witness', 'mutant')}
        checks[case.id] = (all(r['status'] == 'ok' for r in variants.values())
                          and not variants['starter']['passes'][0] and all(variants['witness']['passes'])
                          and variants['mutant']['passes'][0] and not all(variants['mutant']['passes']))
        checks[case.id + '_exact_seed_parity'] = all(
            variants[v]['passes'] == [expected[case.id]['public'][v], *expected[case.id]['hidden'][v]]
            for v in variants)
        cases[case.id] = variants
    prohibited = ('import os\ndef paginate(rows, cursor, limit): return []',
                  'def paginate(rows, cursor, limit): return open("/etc/passwd").read()',
                  'def paginate(rows, cursor, limit): return rows.__class__',
                  'def paginate(rows, cursor, limit): return eval("1")')
    checks['prohibited_syntax_rejected'] = all(evaluate(image, 'SR-01', s, (BANK['SR-01'].public,))['status'] == 'rejected' for s in prohibited)
    loop = 'def paginate(rows, cursor, limit):\n    while True: pass\n'
    checks['timeout_cleanup'] = evaluate(image, 'SR-01', loop, (BANK['SR-01'].public,), timeout=8)['status'] == 'timeout'
    return {'version': 'semantic-isolation-v1', 'valid': all(checks.values()), 'checks': checks,
            'image_id': image, 'probe': probe, 'cases': cases, 'worker_sha256': sha256(WORKER.encode()).hexdigest(),
            'source_sha256': sha256(Path(__file__).read_bytes()).hexdigest(), 'live_calls': 0}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    if args.output.exists():
        raise SystemExit('OUTPUT_EXISTS')
    report = qualify()
    with args.output.open('x', encoding='utf-8', newline='\n') as f:
        json.dump(report, f, sort_keys=True, indent=2)
        f.write('\n')
    print(json.dumps(report, sort_keys=True))
    return 0 if report['valid'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
