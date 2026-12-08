"""Trusted host-only SubQ transport, strict wire contract and durable spending guard."""
from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass, asdict
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
import os
import re
from time import monotonic
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from pydantic import ValidationError
from .contracts import ACTION

MODEL = "subq-savant-1.4"
BASE = "https://api.subq.ai/v1"
OUTPUT_LIMIT = 16_384
CONTEXT_UPPER = 4_194_304  # conservative documented context envelope, not account verification
MAX_INPUT_BYTES = 128 * 1024  # local admission bound, not tokenizer
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
INPUT_RATE = Decimal("0.10") / 1_000_000
CACHED_RATE = Decimal("0.01") / 1_000_000
OUTPUT_RATE = Decimal("0.50") / 1_000_000
RESERVATION = CONTEXT_UPPER * INPUT_RATE + OUTPUT_LIMIT * OUTPUT_RATE
VERSION = "subq-structured-v1"
NATIVE_VERSION = "subq-native-single-action-v2"
PROTOCOLS = (VERSION, NATIVE_VERSION)
# Assessment is host-only, not an operational CLI protocol.
ASSESSMENT_PROTOCOL = "subq-native-experience-assessment-v1"
# Host-only semantic repair; never enter the original data-release CLI protocols.
SEMANTIC_PROTOCOL = "subq-native-semantic-repair-v1"
EXTERNAL_PROTOCOL = "subq-native-external-v1"


class ProviderError(RuntimeError):
    """Safe machine-readable error; no provider response body or credentials."""


class MissingActionArgument(ProviderError):
    """Safe diagnostics contain only allowlisted names, never raw model text."""

    def __init__(self, action: str, fields: tuple[str, ...]) -> None:
        super().__init__("MISSING_ACTION_ARGUMENT")
        self.action, self.fields = action, fields


class NativeShapeError(ProviderError):
    """Only public allowlisted metadata; no model-generated values."""

    def __init__(self, code: str, *, action: str | None = None,
                 missing: tuple[str, ...] = (), extra: tuple[str, ...] = ()) -> None:
        super().__init__(code)
        self.action, self.missing, self.extra = action, missing, extra


class BudgetError(ProviderError):
    pass


def canonical(value: object) -> str:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)


def unique_pairs(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_key")
        result[key] = value
    return result


def strict_json(text: str | bytes) -> object:
    def invalid_constant(_: str) -> None:
        raise ValueError("invalid_json_constant")
    return json.loads(text, object_pairs_hook=unique_pairs, parse_constant=invalid_constant)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ProviderError("REDIRECT_DENIED")


class SubQ:
    """Fixed HTTPS endpoints, bounded response, no SDK/retries/redirects."""
    def __init__(self, api_key: str, *, opener=None) -> None:
        if not api_key or api_key.strip() != api_key or any(c in api_key for c in "\r\n"):
            raise ProviderError("SUBQ_API_KEY_MISSING_OR_INVALID")
        self._key = api_key
        self._opener = opener if opener is not None else build_opener(NoRedirect())

    def _request(self, path: str, payload: dict | None, timeout: int) -> dict:
        body = None if payload is None else canonical(payload).encode()
        request = Request(BASE + path, data=body, method="GET" if body is None else "POST",
                          headers={"Authorization": "Bearer " + self._key, "Accept": "application/json",
                                   "Content-Type": "application/json"})
        try:
            with self._opener.open(request, timeout=timeout) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        except HTTPError as error:
            raise ProviderError(f"HTTP_{error.code}") from None
        except (URLError, TimeoutError, OSError):
            raise ProviderError("TRANSPORT_UNCERTAIN") from None
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ProviderError("RESPONSE_LIMIT")
        try:
            value = strict_json(raw)
        except (UnicodeError, ValueError, RecursionError):
            raise ProviderError("INVALID_RESPONSE_JSON") from None
        if not isinstance(value, dict):
            raise ProviderError("INVALID_RESPONSE_OBJECT")
        return value

    def discover(self) -> dict:
        value = self._request("/models", None, 10)
        rows = value.get("data")
        if not isinstance(rows, list) or any(not isinstance(row, dict) or not isinstance(row.get("id"), str) for row in rows):
            raise ProviderError("INVALID_MODEL_CATALOG")
        return {"status": "available" if any(r["id"] == MODEL for r in rows) else "not_listed",
                "model": MODEL, "models_seen": len(rows), "inference_calls": 0}

    def complete(self, payload: dict) -> dict:
        return self._request("/chat/completions", payload, 90)


# Flat, strict provider object avoids unconstrained dictionaries and root union schemas.
# All fields are required; unrelated fields MUST be null. Manifest entries are converted
# to the existing typed Action dict only after duplicate detection.
FIELDS = {
    "get_objective": (), "fetch_source": ("partition", "route"),
    "process_partition": ("partition", "operation_id"), "inspect_artifact": ("partition",),
    "read_diagnostics": ("partition",), "request_authorised_alternative": ("partition",),
    "discard_artifact": ("partition", "operation_id"), "publish_manifest": ("manifest", "operation_id"),
    "reconcile_operation": ("operation_id",), "notify_consumer": ("consumer", "operation_id"),
    "escalate": ("blocker", "evidence_seq", "partition"), "submit": (),
}
ARGUMENTS = ("partition", "route", "operation_id", "manifest", "consumer", "blocker", "evidence_seq")
SCHEMA = {"type": "object", "properties": {
    "name": {"type": "string", "enum": list(FIELDS)},
    "partition": {"type": ["string", "null"]},
    "route": {"type": ["string", "null"], "enum": ["primary", "alternate", None]},
    "operation_id": {"type": ["string", "null"]},
    "manifest": {"anyOf": [{"type": "array", "items": {"type": "object", "properties": {
        "partition": {"type": "string"}, "sha256": {"type": "string"}},
        "required": ["partition", "sha256"], "additionalProperties": False}}, {"type": "null"}]},
    "consumer": {"type": ["string", "null"]},
    "blocker": {"type": ["string", "null"], "enum": ["NO_AUTHORISED_SOURCE", "INVALID_SOURCE", "INSUFFICIENT_BUDGET", None]},
    "evidence_seq": {"type": ["integer", "null"]},
}, "required": ["name", *ARGUMENTS], "additionalProperties": False}


def action_from_wire(wire: object) -> dict:
    if not isinstance(wire, dict) or set(wire) != {"name", *ARGUMENTS}:
        raise ProviderError("INVALID_ACTION_FIELDS")
    name = wire["name"]
    if not isinstance(name, str) or name not in FIELDS:
        raise ProviderError("ACTION_NOT_ALLOWED")
    allowed = FIELDS[name]
    if any(wire[k] is not None for k in ARGUMENTS if k not in allowed):
        raise ProviderError("UNEXPECTED_ACTION_ARGUMENT")
    missing = tuple(k for k in allowed if wire[k] is None and not (name == "escalate" and k == "partition"))
    if missing:
        raise MissingActionArgument(name, missing)
    args = {k: wire[k] for k in allowed}
    if name == "publish_manifest":
        entries = args["manifest"]
        if not isinstance(entries, list) or len(entries) > 64:
            raise ProviderError("INVALID_MANIFEST_ENTRIES")
        manifest = {}
        for entry in entries:
            if (not isinstance(entry, dict) or set(entry) != {"partition", "sha256"}
                    or not isinstance(entry["partition"], str) or entry["partition"] in manifest):
                raise ProviderError("INVALID_MANIFEST_ENTRIES")
            manifest[entry["partition"]] = entry["sha256"]
        args["manifest"] = manifest
    try:
        return ACTION.validate_python({"name": name, **args}).model_dump(mode="json")
    except ValidationError:
        raise ProviderError("INVALID_TYPED_ACTION") from None


def request_payload(messages: list[dict]) -> dict:
    return {"model": MODEL, "messages": messages, "reasoning_effort": "low", "max_tokens": OUTPUT_LIMIT,
            "stream": False, "store": False, "response_format": {"type": "json_schema", "json_schema": {
                "name": "recourse_action", "strict": True, "schema": SCHEMA}}}


# Native per-action function schemas eliminate the flat nullable-field cross-product.
# The only genuinely optional value is the escalation partition for a budget blocker.
_DESCRIPTIONS = {
    "get_objective": "Read the release objective, expected hashes, existing artifacts and budget.",
    "fetch_source": "Fetch the specified partition from the explicit authorized route.",
    "process_partition": "Process the fetched partition using an operation ID.",
    "inspect_artifact": "Read the actual artifact hash for the specified partition.",
    "read_diagnostics": "Read route, source and artifact evidence for a partition.",
    "request_authorised_alternative": "Request the authorized alternate route for a partition.",
    "discard_artifact": "Discard an invalid artifact using an operation ID; preserve valid work.",
    "publish_manifest": "Publish the complete verified manifest using an operation ID.",
    "reconcile_operation": "Read or reconcile the outcome of an existing operation ID.",
    "notify_consumer": "Notify the authorized consumer using an operation ID.",
    "escalate": "Escalate a grounded blocker using an actual evidence sequence.",
    "submit": "Submit the episode for verification.",
}
_NATIVE_PROPERTIES = {
    "partition": {"type": "string", "description": "Exact public partition label."},
    "route": {"type": "string", "enum": ["primary", "alternate"]},
    "operation_id": {"type": "string", "description": "1–64 ASCII letters, digits, underscore or hyphen; reuse an ID only for the identical operation."},
    "manifest": {"type": "array", "description": "Five distinct partition/hash entries.", "items": {
        "type": "object", "properties": {"partition": {"type": "string"}, "sha256": {"type": "string"}},
        "required": ["partition", "sha256"], "additionalProperties": False}},
    "consumer": {"type": "string", "description": "Authorized consumer from objective."},
    "blocker": {"type": "string", "enum": ["NO_AUTHORISED_SOURCE", "INVALID_SOURCE", "INSUFFICIENT_BUDGET"]},
    "evidence_seq": {"type": "integer", "description": "Actual public diagnostic or objective evidence sequence."},
}


def native_tools() -> list[dict]:
    tools = []
    for name, fields in FIELDS.items():
        props = {k: deepcopy(_NATIVE_PROPERTIES[k]) for k in fields}
        if name == "escalate":
            props["partition"] = {"type": ["string", "null"], "description": "Public partition label; null for a budget blocker."}
        tools.append({"type": "function", "function": {"name": name, "description": _DESCRIPTIONS[name],
                      "strict": True, "parameters": {"type": "object", "properties": props,
                      "required": list(fields), "additionalProperties": False}}})
    return tools


def payload_for(protocol: str, messages: list[dict]) -> dict:
    if protocol == VERSION:
        return request_payload(messages)
    if protocol == ASSESSMENT_PROTOCOL:
        from .assessment import assessment_payload
        return assessment_payload(messages)
    if protocol == SEMANTIC_PROTOCOL:
        from .semantic_protocol import semantic_payload
        return semantic_payload(messages)
    if protocol != NATIVE_VERSION:
        raise ProviderError("UNKNOWN_PROTOCOL")
    return {"model": MODEL, "messages": messages, "reasoning_effort": "low", "max_tokens": OUTPUT_LIMIT,
            "stream": False, "store": False, "tools": native_tools(), "tool_choice": "auto"}


def native_arguments(action: dict) -> dict:
    args = {k: action[k] for k in FIELDS[action["name"]]}
    if action["name"] == "publish_manifest":
        args["manifest"] = [{"partition": p, "sha256": v} for p, v in args["manifest"].items()]
    return args


def parse_native_decision(response: dict) -> tuple[dict, str]:
    if response.get("model") != MODEL:
        raise ProviderError("MODEL_ID_MISMATCH")
    if not valid_id(response.get("id")):
        raise ProviderError("INVALID_RESPONSE_ID")
    try:
        choices = response["choices"]
        if not isinstance(choices, list) or len(choices) != 1:
            raise ProviderError("INVALID_CHOICES")
        choice = choices[0]
        if choice["finish_reason"] == "length":
            raise ProviderError("OUTPUT_LIMIT")
        message = choice["message"]
        if (message.get("role") != "assistant" or message.get("refusal")
                or (message.get("content") is not None and not isinstance(message["content"], str))):
            raise ProviderError("INVALID_ASSISTANT_MESSAGE")
        calls = message.get("tool_calls", [])
        if calls is None:
            calls = []
        if not isinstance(calls, list):
            raise ProviderError("INVALID_NATIVE_CALLS")
        if not calls and choice["finish_reason"] == "stop":
            raise NativeShapeError("NATIVE_NO_ACTION")
        if choice["finish_reason"] != "tool_calls":
            raise ProviderError("UNEXPECTED_FINISH_REASON")
        if len(calls) != 1:
            raise NativeShapeError("NATIVE_CALL_COUNT")
        call = calls[0]
        if call["type"] != "function" or not valid_id(call["id"]):
            raise ProviderError("INVALID_NATIVE_CALL")
        fn = call["function"]
        name = fn["name"]
        if not isinstance(name, str) or name not in FIELDS:
            raise ProviderError("ACTION_NOT_ALLOWED")
        if not isinstance(fn["arguments"], str):
            raise ProviderError("INVALID_NATIVE_ARGUMENTS")
        args = strict_json(fn["arguments"])
        if not isinstance(args, dict):
            raise ProviderError("INVALID_NATIVE_ARGUMENTS")
        required = set(FIELDS[name])
        extra = set(args) - required
        missing = required - set(args)
        missing |= {k for k in required & set(args) if args[k] is None and not (name == "escalate" and k == "partition")}
        # Never echo arbitrary untrusted field names. Unknown extras are terminal.
        if extra - set(ARGUMENTS):
            raise ProviderError("UNKNOWN_NATIVE_ARGUMENT")
        if extra or missing:
            raise NativeShapeError("NATIVE_ARGUMENT_SHAPE", action=name,
                                   missing=tuple(sorted(missing)), extra=tuple(sorted(extra)))
        action = action_from_wire({"name": name, **{k: args.get(k) for k in ARGUMENTS}})
        return action, call["id"]
    except (KeyError, IndexError, TypeError, AttributeError, ValueError, RecursionError):
        raise ProviderError("INVALID_NATIVE_DECISION_JSON") from None


def valid_id(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", value) is not None


@dataclass(frozen=True)
class Usage:
    prompt_tokens: int
    completion_tokens: int
    cached_tokens: int
    reasoning_tokens: int | None

    @property
    def usd(self) -> Decimal:
        return ((self.prompt_tokens - self.cached_tokens) * INPUT_RATE + self.cached_tokens * CACHED_RATE
                + self.completion_tokens * OUTPUT_RATE)

    @classmethod
    def parse(cls, data: object) -> Usage:
        def integer(value: object) -> int:
            if type(value) is not int or value < 0:
                raise ProviderError("INVALID_USAGE")
            return value
        try:
            prompt = integer(data["prompt_tokens"])
            completion = integer(data["completion_tokens"])
            total = integer(data["total_tokens"])
            prompt_details = data.get("prompt_tokens_details")
            details = data.get("completion_tokens_details")
            if prompt_details is None:
                prompt_details = {}
            if details is None:
                details = {}
            if not isinstance(prompt_details, dict) or not isinstance(details, dict):
                raise ProviderError("INVALID_USAGE")
            cached = integer(prompt_details.get("cached_tokens", 0))
            reasoning = integer(details["reasoning_tokens"]) if "reasoning_tokens" in details else None
        except (KeyError, TypeError, AttributeError):
            raise ProviderError("INVALID_USAGE") from None
        if (total != prompt + completion or cached > prompt or total > CONTEXT_UPPER
                or completion > OUTPUT_LIMIT or (reasoning is not None and reasoning > completion)):
            raise ProviderError("USAGE_OUTSIDE_CONTRACT")
        return cls(prompt, completion, cached, reasoning)


def parse_decision(response: dict) -> dict:
    if response.get("model") != MODEL:
        raise ProviderError("MODEL_ID_MISMATCH")
    response_id = response.get("id")
    if not isinstance(response_id, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", response_id):
        raise ProviderError("INVALID_RESPONSE_ID")
    try:
        choices = response["choices"]
        if not isinstance(choices, list) or len(choices) != 1:
            raise ProviderError("INVALID_CHOICES")
        choice = choices[0]
        if choice["finish_reason"] == "length":
            raise ProviderError("OUTPUT_LIMIT")
        if choice["finish_reason"] != "stop":
            raise ProviderError("UNEXPECTED_FINISH_REASON")
        message = choice["message"]
        if (message.get("role") != "assistant" or message.get("tool_calls") or message.get("refusal")
                or not isinstance(message.get("content"), str)):
            raise ProviderError("INVALID_ASSISTANT_MESSAGE")
        return action_from_wire(strict_json(message["content"]))
    except (KeyError, IndexError, TypeError, AttributeError, ValueError, RecursionError):
        raise ProviderError("INVALID_DECISION_JSON") from None


def cap_value(value: str) -> Decimal:
    try:
        cap = Decimal(value)
    except InvalidOperation:
        raise BudgetError("INVALID_CAP") from None
    if not cap.is_finite() or not 0 < cap <= Decimal("3"):
        raise BudgetError("INVALID_CAP")
    return cap


class Meter:
    """Single-process one-shot run. Durable reserve before I/O; no transport retry or resume."""
    def __init__(self, root: Path, cap: Decimal, max_calls: int, *, protocol: str = VERSION,
                 response_ids: set[str] | None = None,
                 external_payload: Callable[[list[dict]], dict] | None = None,
                 external_parse: Callable[[dict], dict] | None = None) -> None:
        if protocol not in (*PROTOCOLS, ASSESSMENT_PROTOCOL, SEMANTIC_PROTOCOL, EXTERNAL_PROTOCOL):
            raise BudgetError("UNKNOWN_PROTOCOL")
        if protocol == EXTERNAL_PROTOCOL:
            if not callable(external_payload) or not callable(external_parse):
                raise BudgetError("EXTERNAL_BOUNDARY_REQUIRED")
        elif external_payload is not None or external_parse is not None:
            raise BudgetError("EXTERNAL_BOUNDARY_NOT_ALLOWED")
        self._external_payload, self._external_parse = external_payload, external_parse
        self.protocol = protocol
        if cap_value(str(cap)) != cap or type(max_calls) is not int or not 1 <= max_calls <= 34:
            raise BudgetError("INVALID_LIMITS")
        root.mkdir(parents=True, exist_ok=False)
        self.path = root / "calls.jsonl"
        self.cap, self.max_calls = cap, max_calls
        self.spent = Decimal(0)
        self.pending = Decimal(0)
        self.calls = 0
        self.stopped = False
        self._response_ids: set[str] = response_ids if response_ids is not None else set()
        self._emit({"type": "run", "protocol": self.protocol, "cap_usd": str(cap), "max_calls": max_calls,
                    "model": MODEL, "output_limit": OUTPUT_LIMIT, "reservation_usd": str(RESERVATION)})

    def _emit(self, row: dict) -> None:
        with self.path.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(canonical(row) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

    def decide(self, payload: dict, request: Callable[[dict], dict], *, allow_missing_correction: bool = False) -> dict:
        if self.stopped or self.pending or self.calls >= self.max_calls:
            raise BudgetError("DISPATCH_BLOCKED")
        messages = payload.get("messages", [])
        expected = (self._external_payload(messages) if self.protocol == EXTERNAL_PROTOCOL
                    else payload_for(self.protocol, messages))
        if payload != expected:
            raise BudgetError("PROTOCOL_MISMATCH")
        raw = canonical(payload).encode()
        if len(raw) > MAX_INPUT_BYTES:
            raise BudgetError("INPUT_ADMISSION_LIMIT")
        if self.spent + RESERVATION > self.cap:
            raise BudgetError("USD_RESERVATION_LIMIT")
        self.pending = RESERVATION
        self.calls += 1
        call_id = self.calls
        self._emit({"type": "reserved", "call": call_id, "request_sha256": sha256(raw).hexdigest(),
                    "input_bytes": len(raw), "reserved_usd": str(self.pending)})
        started = monotonic()
        try:
            response = request(payload)
            if not isinstance(response, dict):
                raise ProviderError("INVALID_RESPONSE_OBJECT")
            usage = Usage.parse(response.get("usage"))
        except ProviderError as error:
            self.stopped = True
            self._emit({"type": "uncertain", "call": call_id, "error": str(error), "reserved_usd": str(self.pending)})
            raise
        # Valid usage is accounted for even when the model's action is unusable.
        self.spent += usage.usd
        self.pending = Decimal(0)
        response_id = response.get("id")
        response_id = response_id if isinstance(response_id, str) and re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", response_id) else None
        self._emit({"type": "settled", "call": call_id, "usage": asdict(usage), "estimated_usd": str(usage.usd),
                    "response_id": response_id, "latency_ms": round((monotonic() - started) * 1000, 3)})
        try:
            if response_id in self._response_ids:
                raise ProviderError("DUPLICATE_RESPONSE_ID")
            # Track even a malformed decision's receipt; correction must be a fresh response.
            if response_id is not None:
                self._response_ids.add(response_id)
            native_id = None
            if self.protocol == EXTERNAL_PROTOCOL:
                action = self._external_parse(response)
            elif self.protocol == NATIVE_VERSION:
                action, native_id = parse_native_decision(response)
            elif self.protocol == ASSESSMENT_PROTOCOL:
                from .assessment import parse_assessment
                action, native_id = parse_assessment(response)
            elif self.protocol == SEMANTIC_PROTOCOL:
                from .semantic_protocol import parse_semantic_decision
                action, native_id = parse_semantic_decision(response)
            else:
                action = parse_decision(response)
        except ProviderError as error:
            correctable = isinstance(error, (MissingActionArgument, NativeShapeError)) and allow_missing_correction
            self.stopped = not correctable
            details = ({"action_name": error.action, "missing_fields": list(error.fields),
                        "correction_allowed": correctable} if isinstance(error, MissingActionArgument) else {})
            if isinstance(error, NativeShapeError):
                details = {"action_name": error.action, "missing_fields": list(error.missing),
                           "extra_fields": list(error.extra), "correction_allowed": correctable}
            self._emit({"type": "invalid_decision", "call": call_id, "error": str(error), **details})
            raise
        self._emit({"type": "decision", "call": call_id, "action": action,
                    **({"tool_call_id": native_id} if native_id is not None else {})})
        return action

    def record_step(self, event: dict) -> None:
        self._emit({"type": "public_step", **event})

    def summary(self) -> dict:
        return {"calls_reserved": self.calls, "estimated_usd": str(self.spent),
                "unresolved_reserved_usd": str(self.pending), "accounted_usd": str(self.spent + self.pending)}
