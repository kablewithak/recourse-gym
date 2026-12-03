"""G4.1 deterministic protocol/guard qualification. Never sends a SubQ request."""
from __future__ import annotations

from decimal import Decimal
from io import BytesIO
import json
from pathlib import Path
from urllib.error import HTTPError, URLError

from .bank import episode, reference
from .provider import (ARGUMENTS, BASE, FIELDS, MODEL, OUTPUT_LIMIT, RESERVATION,
                       SCHEMA, Meter, NoRedirect, ProviderError, SubQ, Usage, action_from_wire,
                       canonical, cap_value, request_payload, strict_json)
from .savant import execute, messages
from .trusted import read


def wire(action: dict) -> dict:
    args = {k: action.get(k) for k in ARGUMENTS}
    if action["name"] == "fetch_source":
        args["route"] = action.get("route", "primary")
    if action["name"] == "publish_manifest":
        args["manifest"] = [{"partition": p, "sha256": v} for p, v in action["manifest"].items()]
    return {"name": action["name"], **args}


def response(action: dict, **overrides) -> dict:
    return {"model": MODEL, "id": "fake-receipt", "choices": [{"finish_reason": "stop", "message": {
        "role": "assistant", "content": canonical(wire(action)), "reasoning_content": "PRIVATE_REASONING_SENTINEL"}}],
        "usage": {"prompt_tokens": 1000, "completion_tokens": 500, "total_tokens": 1500,
                  "prompt_tokens_details": {"cached_tokens": 200}, "completion_tokens_details": {"reasoning_tokens": 400}},
        **overrides}


def failed(fn, code: str) -> bool:
    try:
        fn()
    except ProviderError as error:
        return str(error) == code
    return False


class FakeOpener:
    def __init__(self, value=None, error=None):
        self.value, self.error, self.requests = value, error, []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        if self.error is not None:
            raise self.error
        return BytesIO(canonical(self.value).encode())


def qualify_provider(root: Path) -> dict:
    root.mkdir(parents=True, exist_ok=False)
    checks: dict[str, bool] = {}
    key = "FAKE_KEY_NEVER_PERSIST"
    good = FakeOpener({"data": [{"id": MODEL}, {"id": "other"}]})
    checks["discovery"] = SubQ(key, opener=good).discover() == {"status": "available", "model": MODEL, "models_seen": 2, "inference_calls": 0}
    req, timeout = good.requests[0]
    checks["discovery_get_only"] = req.full_url == BASE + "/models" and req.get_method() == "GET" and req.data is None and timeout == 10
    checks["header_only_key"] = req.get_header("Authorization") == "Bearer " + key and key not in req.full_url
    checks["not_listed"] = SubQ(key, opener=FakeOpener({"data": [{"id": "other"}]})).discover()["status"] == "not_listed"
    checks["invalid_catalog"] = failed(lambda: SubQ(key, opener=FakeOpener({"data": [{}]})).discover(), "INVALID_MODEL_CATALOG")
    checks["missing_key"] = failed(lambda: SubQ("", opener=good), "SUBQ_API_KEY_MISSING_OR_INVALID") and len(good.requests) == 1
    checks["auth_failure"] = failed(lambda: SubQ(key, opener=FakeOpener(error=HTTPError(BASE, 401, key, {}, None))).discover(), "HTTP_401")
    checks["transport_failure"] = failed(lambda: SubQ(key, opener=FakeOpener(error=URLError(key))).discover(), "TRANSPORT_UNCERTAIN")
    checks["redirect_denied"] = failed(lambda: NoRedirect().redirect_request(None, None, 302, "", {}, "https://example.invalid"), "REDIRECT_DENIED")
    class RawOpener:
        def __init__(self, raw):
            self.raw = raw
        def open(self, request, timeout):
            return BytesIO(self.raw)
    checks["invalid_http_json"] = failed(lambda: SubQ(key, opener=RawOpener(b"not-json")).discover(), "INVALID_RESPONSE_JSON")
    checks["duplicate_http_json"] = failed(lambda: SubQ(key, opener=RawOpener(b'{"data":[],"data":[]}')).discover(), "INVALID_RESPONSE_JSON")
    checks["response_size_limit"] = failed(lambda: SubQ(key, opener=RawOpener(b" " * (2*1024*1024+1))).discover(), "RESPONSE_LIMIT")
    payload = request_payload(messages([]))
    post = FakeOpener(response({"name": "get_objective"}))
    SubQ(key, opener=post).complete(payload)
    req, timeout = post.requests[0]
    checks["completion_post"] = req.full_url == BASE + "/chat/completions" and req.get_method() == "POST" and strict_json(req.data) == payload and timeout == 90
    checks["frozen_protocol"] = payload["model"] == MODEL and payload["max_tokens"] == OUTPUT_LIMIT and payload["reasoning_effort"] == "low" and payload["store"] is False and payload["stream"] is False and payload["response_format"]["json_schema"]["strict"] is True and "tools" not in payload
    checks["exact_allowlist"] = set(FIELDS) == {"get_objective", "fetch_source", "process_partition", "inspect_artifact", "read_diagnostics", "request_authorised_alternative", "discard_artifact", "publish_manifest", "reconcile_operation", "notify_consumer", "escalate", "submit"} and SCHEMA["additionalProperties"] is False
    checks["schema_private_tool_denied"] = failed(lambda: action_from_wire(wire({"name": "read_file"})), "ACTION_NOT_ALLOWED")
    checks["unknown_field_denied"] = failed(lambda: action_from_wire({**wire({"name": "submit"}), "path": "private"}), "INVALID_ACTION_FIELDS")
    checks["unused_argument_denied"] = failed(lambda: action_from_wire(wire({"name": "submit", "partition": "p1"})), "UNEXPECTED_ACTION_ARGUMENT")
    checks["missing_argument_denied"] = failed(lambda: action_from_wire(wire({"name": "process_partition", "partition": "p1"})), "MISSING_ACTION_ARGUMENT")
    checks["typed_argument_denied"] = failed(lambda: action_from_wire(wire({"name": "escalate", "blocker": "INSUFFICIENT_BUDGET", "evidence_seq": True})), "INVALID_TYPED_ACTION")
    duplicate = wire({"name": "publish_manifest", "operation_id": "pub", "manifest": {"p1": "a"*64}})
    duplicate["manifest"] *= 2
    checks["duplicate_manifest_denied"] = failed(lambda: action_from_wire(duplicate), "INVALID_MANIFEST_ENTRIES")
    checks["manifest_roundtrip"] = action_from_wire(wire({"name": "publish_manifest", "operation_id": "pub", "manifest": {"p1": "a"*64}}))["manifest"] == {"p1": "a"*64}
    checks["known_usage_price"] = Usage.parse(response({"name": "submit"})["usage"]).usd == Decimal("0.000332")
    invalid_usages = [
        {"prompt_tokens": True, "completion_tokens": 0, "total_tokens": 1},
        {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 3},
        {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2, "prompt_tokens_details": {"cached_tokens": 2}},
        {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2, "completion_tokens_details": {"reasoning_tokens": 2}},
    ]
    checks["invalid_usage_components"] = failed(lambda: Usage.parse(invalid_usages[0]), "INVALID_USAGE") and all(failed(lambda v=v: Usage.parse(v), "USAGE_OUTSIDE_CONTRACT") for v in invalid_usages[1:])
    checks["nonfinite_cap_denied"] = all(failed(lambda v=v: cap_value(v), "INVALID_CAP") for v in ("NaN", "Infinity", "-1", "0", "3.1"))
    meter = Meter(root / "guard", Decimal("1"), 1)
    def inspect_reservation(_):
        rows = [json.loads(l) for l in meter.path.read_text().splitlines()]
        checks["reservation_before_dispatch"] = rows[-1]["type"] == "reserved" and Decimal(rows[-1]["reserved_usd"]) == RESERVATION
        return response({"name": "get_objective"})
    checks["valid_decision"] = meter.decide(payload, inspect_reservation) == {"name": "get_objective"}
    checks["settled_usage"] = meter.spent == Decimal("0.000332") and meter.pending == 0
    checks["call_cap"] = failed(lambda: meter.decide(payload, lambda _: None), "DISPATCH_BLOCKED") and meter.calls == 1
    duplicate_id = Meter(root / "duplicate-id", Decimal("1"), 2)
    duplicate_id.decide(payload, lambda _: response({"name": "get_objective"}))
    checks["duplicate_receipt_blocks_action"] = failed(lambda: duplicate_id.decide(payload, lambda _: response({"name": "submit"})), "DUPLICATE_RESPONSE_ID") and duplicate_id.spent == Decimal("0.000664") and duplicate_id.pending == 0
    small = Meter(root / "small", Decimal("0.1"), 2)
    checks["dollar_cap_no_dispatch"] = failed(lambda: small.decide(payload, lambda _: None), "USD_RESERVATION_LIMIT") and small.calls == 0
    checks["protocol_mutation_no_dispatch"] = failed(lambda: small.decide({**payload, "max_tokens": 999}, lambda _: None), "PROTOCOL_MISMATCH") and small.calls == 0
    checks["input_limit_no_dispatch"] = failed(lambda: small.decide(request_payload(messages([], "x"*140000)), lambda _: None), "INPUT_ADMISSION_LIMIT") and small.calls == 0
    cases = {
        "missing_usage": (response({"name": "submit"}, usage=None), "INVALID_USAGE", True),
        "usage_over_cap": (response({"name": "submit"}, usage={"prompt_tokens": 100, "completion_tokens": OUTPUT_LIMIT+1, "total_tokens": OUTPUT_LIMIT+101}), "USAGE_OUTSIDE_CONTRACT", True),
        "wrong_model": (response({"name": "submit"}, model="other"), "MODEL_ID_MISMATCH", False),
        "truncation": (response({"name": "submit"}, choices=[{"finish_reason": "length"}]), "OUTPUT_LIMIT", False),
        "private_action": (response({"name": "execute_code"}), "ACTION_NOT_ALLOWED", False),
        "duplicate_json": (response({"name": "submit"}, choices=[{"finish_reason": "stop", "message": {"role": "assistant", "content": '{"name":"submit","name":"reset"}'}}]), "INVALID_DECISION_JSON", False),
        "native_tool_call": (response({"name": "submit"}, choices=[{"finish_reason": "stop", "message": {"role": "assistant", "tool_calls": [{}], "content": canonical(wire({"name": "submit"}))}}]), "INVALID_ASSISTANT_MESSAGE", False),
        "invalid_receipt_id": (response({"name": "submit"}, id=None), "INVALID_RESPONSE_ID", False),
    }
    for name, (value, code, uncertain) in cases.items():
        m = Meter(root / name, Decimal("1"), 2)
        checks[name] = (failed(lambda: m.decide(payload, lambda _: value), code)
                        and m.calls == 1 and m.pending == (RESERVATION if uncertain else 0)
                        and m.spent == (0 if uncertain else Decimal("0.000332"))
                        and failed(lambda: m.decide(payload, lambda _: None), "DISPATCH_BLOCKED"))
    m = Meter(root / "network", Decimal("1"), 2)
    def uncertain_request(_):
        raise ProviderError("TRANSPORT_UNCERTAIN")
    checks["uncertain_transport_retains_bound"] = failed(lambda: m.decide(payload, uncertain_request), "TRANSPORT_UNCERTAIN") and m.pending == RESERVATION and failed(lambda: m.decide(payload, lambda _: None), "DISPATCH_BLOCKED")
    try:
        Meter(root / "network", Decimal("1"), 2)
    except FileExistsError:
        checks["same_run_no_restart"] = True
    else:
        checks["same_run_no_restart"] = False
    def fake_probe(p):
        history = json.loads(p["messages"][1]["content"])["history"]
        return response({"name": "get_objective"} if not history else {"name": "fetch_source", "partition": min(history[0]["observation"]["evidence"]["partitions"]), "route": "primary"}, id=f"fake-{len(history)+1}")
    probe = execute("probe", root / "probe", Decimal("1"), fake_probe)
    checks["real_gateway_two_call_probe"] = probe["error"] is None and probe["result"]["status"] == "protocol_qualified" and probe["calls_reserved"] == 2
    # Record a public reference trajectory through a separate real gateway; replay only its
    # public actions through the model boundary on a fresh episode. No claim of model skill.
    expected = []
    with episode(root / "reference.sqlite3", "01") as send:
        def capture(name, **args):
            action = {"name": name, **args}
            observation = send(name, **args)
            expected.append({"action": action_from_wire(wire(action)), "observation": observation})
            return observation
        reference(capture)
    def fake_episode(p):
        public = json.loads(p["messages"][1]["content"])
        history = public["history"]
        if set(public) != {"actions_and_arguments", "history", "instruction"} or history != expected[:len(history)]:
            raise ProviderError("PUBLIC_TRANSCRIPT_MISMATCH")
        return response(expected[len(history)]["action"], id=f"fake-{len(history)+1}")
    smoke = execute("smoke", root / "smoke", Decimal("1"), fake_episode)
    checks["full_gateway_recovery"] = smoke["error"] is None and smoke["result"]["verification"]["valid"] and smoke["result"]["grade"]["reward"] == 1 and smoke["calls_reserved"] == len(expected) and smoke["result"]["history"] == expected
    rejected = execute("smoke", root / "rejected", Decimal("1"), lambda _: response({"name": "reset"}))
    checks["invalid_model_action_no_effect"] = rejected["result"]["status"] == "ACTION_NOT_ALLOWED" and rejected["calls_reserved"] == 1 and len(read(root / "rejected" / "episode.sqlite3")[1]) == 0
    checks["no_raw_reasoning_or_key_in_evidence"] = all("PRIVATE_REASONING_SENTINEL" not in p.read_text() and key not in p.read_text() for p in root.rglob("*.json*") if p.is_file())
    report = {"valid": all(checks.values()), "checks": checks, "fake_probe_actions": probe["result"].get("actions"),
              "fake_smoke_actions": smoke["result"].get("actions"), "fake_smoke_reward": smoke["result"].get("grade", {}).get("reward"),
              "live_model_calls": 0, "actual_spend_usd": "0", "reservation_usd": str(RESERVATION)}
    (root / "report.json").write_text(canonical(report)+"\n", encoding="utf-8")
    return report
