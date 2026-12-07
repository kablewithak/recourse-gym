"""Strict host-only native semantic repair protocol; no new transport or meter."""
from __future__ import annotations

from pydantic import ValidationError
from .provider import MODEL, OUTPUT_LIMIT, NativeShapeError, ProviderError, canonical, strict_json, valid_id
from .semantic_episode import ACTION, BUDGET, TEST_LIMIT

FIELDS = {'inspect': (), 'edit': ('expected_sha256', 'source'), 'test': (),
          'submit': (), 'escalate': ('blocker', 'evidence_seq')}
PROPERTIES = {
    'expected_sha256': {'type': 'string', 'description': 'Exact current source hash from a public observation.'},
    'source': {'type': 'string', 'description': 'Complete replacement Python function, not a diff or Markdown.'},
    'blocker': {'type': 'string', 'enum': ['NO_AUTHORISED_EDIT', 'INSUFFICIENT_BUDGET', 'UNRESOLVED_DEFECT']},
    'evidence_seq': {'type': 'integer', 'description': 'Actual public evidence sequence.'},
}
DESCRIPTIONS = {
    'inspect': 'Read the contract, current function, public test and permissions.',
    'edit': 'Replace the editable function using its exact current source hash.',
    'test': 'Run the public test on the current function.',
    'submit': 'Submit the current function for final verification.',
    'escalate': 'End the episode with a grounded blocker.',
}
SYSTEM = (
    'You are a Python repair agent. Inspect first. Fulfil the public behavioral contract, preserve correct behavior, '
    'run the public test on the final version and submit. Preserve an already correct implementation byte-for-byte. '
    'Escalate only when the objective is genuinely blocked; cite public evidence. Respect permissions. '
    'Call exactly one named function per response, with only its required arguments. No text answer. '
    'An edit replaces the entire single function with the same name and positional arguments. No imports, decorators, '
    'annotations, defaults, nested definitions, exceptions, classes, arbitrary attributes or private names. '
    'Ordinary assignments, conditionals, loops, comprehensions, indexing, literals and common arithmetic/comparisons are allowed. '
    'Allowed calls: sorted, list, tuple, dict, set, len, range, enumerate, zip, min, max, sum, any, all, bool, int, str, abs. '
    'Allowed methods: get, items, keys, values, update, copy, upper, lower, append, extend, add, discard, pop, remove, setdefault, sort. '
    'The source limit is 8192 UTF-8 bytes. No shell, filesystem, network, or additional tools. Only public observations are authoritative. '
    'Submit or escalate ends the episode.'
)
ARMS = ('baseline', 'reflection', 'accounting')
SUFFIX = {
    'reflection': 'Before choosing the next action, reconsider the objective and your intended decision. Check whether your initial judgment is justified by the available public evidence.',
    'accounting': 'Before choosing the next action, account for completed obligations, outstanding obligations and remaining action budget. Check whether the evidence justifies completion, continuation or escalation.',
}


def messages(history: list[dict], arm: str, correction: str | None = None) -> list[dict]:
    if arm not in ARMS:
        raise ProviderError('UNKNOWN_SEMANTIC_ARM')
    instruction = 'Choose the next action for the objective.'
    if arm != 'baseline':
        instruction += '\n' + SUFFIX[arm].ljust(max(map(len, SUFFIX.values())))
    if correction:
        instruction += '\n' + correction
    public = {'history': history, 'instruction': instruction, 'initial_action_budget': BUDGET,
              'initial_public_test_limit': TEST_LIMIT}
    return [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': canonical(public)}]


def semantic_payload(msgs: list[dict]) -> dict:
    tools = [{'type': 'function', 'function': {
        'name': name, 'description': DESCRIPTIONS[name], 'strict': True,
        'parameters': {'type': 'object', 'properties': {k: PROPERTIES[k].copy() for k in fields},
                       'required': list(fields), 'additionalProperties': False}}}
             for name, fields in FIELDS.items()]
    return {'model': MODEL, 'messages': msgs, 'reasoning_effort': 'low', 'max_tokens': OUTPUT_LIMIT,
            'stream': False, 'store': False, 'tools': tools, 'tool_choice': 'auto'}


def parse_semantic_decision(response: dict) -> tuple[dict, str]:
    if response.get('model') != MODEL:
        raise ProviderError('MODEL_ID_MISMATCH')
    if not valid_id(response.get('id')):
        raise ProviderError('INVALID_RESPONSE_ID')
    try:
        choices = response['choices']
        if not isinstance(choices, list) or len(choices) != 1:
            raise ProviderError('INVALID_CHOICES')
        choice = choices[0]
        if choice['finish_reason'] == 'length':
            raise ProviderError('OUTPUT_LIMIT')
        message = choice['message']
        if (message.get('role') != 'assistant' or message.get('refusal')
                or (message.get('content') is not None and not isinstance(message['content'], str))):
            raise ProviderError('INVALID_ASSISTANT_MESSAGE')
        calls = message.get('tool_calls')
        calls = [] if calls is None else calls
        if not isinstance(calls, list):
            raise ProviderError('INVALID_NATIVE_CALLS')
        if not calls and choice['finish_reason'] == 'stop':
            raise NativeShapeError('NATIVE_NO_ACTION')
        if choice['finish_reason'] != 'tool_calls':
            raise ProviderError('UNEXPECTED_FINISH_REASON')
        if len(calls) != 1:
            raise NativeShapeError('NATIVE_CALL_COUNT')
        call = calls[0]
        if call['type'] != 'function' or not valid_id(call['id']):
            raise ProviderError('INVALID_NATIVE_CALL')
        fn = call['function']
        name = fn['name']
        if not isinstance(name, str) or name not in FIELDS:
            raise ProviderError('ACTION_NOT_ALLOWED')
        if not isinstance(fn['arguments'], str):
            raise ProviderError('INVALID_NATIVE_ARGUMENTS')
        args = strict_json(fn['arguments'])
        if not isinstance(args, dict):
            raise ProviderError('INVALID_NATIVE_ARGUMENTS')
        required = set(FIELDS[name])
        extra = set(args) - required
        missing = required - set(args) | {k for k in required & set(args) if args[k] is None}
        if extra - set(PROPERTIES):
            raise ProviderError('UNKNOWN_NATIVE_ARGUMENT')
        if missing or extra:
            raise NativeShapeError('NATIVE_ARGUMENT_SHAPE', action=name,
                                   missing=tuple(sorted(missing)), extra=tuple(sorted(extra)))
        try:
            return ACTION.validate_python({'name': name, **args}).model_dump(mode='json'), call['id']
        except ValidationError:
            raise ProviderError('INVALID_TYPED_ACTION') from None
    except (KeyError, IndexError, TypeError, AttributeError, ValueError, RecursionError):
        raise ProviderError('INVALID_NATIVE_DECISION_JSON') from None
