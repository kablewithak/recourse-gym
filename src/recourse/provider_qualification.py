"""G4.1 deterministic protocol/guard qualification. Never sends a SubQ request."""
from __future__ import annotations

from contextlib import redirect_stdout, redirect_stderr
from decimal import Decimal
from io import BytesIO, StringIO
import json
import shutil
from pathlib import Path
from urllib.error import HTTPError, URLError
from unittest.mock import patch

from .bank import episode, reference
from .provider import (ARGUMENTS, BASE, FIELDS, MODEL, OUTPUT_LIMIT, RESERVATION,
                       SCHEMA, Meter, MissingActionArgument, NativeShapeError, NoRedirect, ProviderError, SubQ, Usage, action_from_wire,
                       NATIVE_VERSION, native_arguments, native_tools, parse_native_decision, payload_for,
                       canonical, cap_value, request_payload, strict_json)
from .savant import CORRECTION_POLICY, NATIVE_CORRECTION_POLICY, execute, main as savant_main, messages, qualified, validate_probe_receipt
from .trusted import read


def wire(action: dict) -> dict:
    args = {k: action.get(k) for k in ARGUMENTS}
    if action["name"] == "fetch_source":
        args["route"] = action.get("route", "primary")
    if action["name"] == "publish_manifest" and action.get("manifest") is not None:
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


def native_response(action: dict, *, ordinal: int = 1, arguments: dict | None = None, **overrides) -> dict:
    return response({"name": "submit"}, id=f"native-{ordinal}", choices=[{"finish_reason": "tool_calls",
        "message": {"role": "assistant", "content": None, "reasoning_content": "PRIVATE_REASONING_SENTINEL",
        "tool_calls": [{"type": "function", "id": f"call-{ordinal}", "function": {
            "name": action["name"], "arguments": canonical(native_arguments(action) if arguments is None else arguments)}}]}}],
        **overrides)


def qualify_native(root: Path, expected: list[dict], checks: dict[str, bool]) -> None:
    protocol = NATIVE_VERSION
    tools = native_tools()
    functions = {t["function"]["name"]: t["function"] for t in tools}
    checks["native_exact_per_action_schemas"] = (len(tools) == len(FIELDS) and set(functions) == set(FIELDS)
        and all(t["type"] == "function" for t in tools) and all(f["strict"] is True
        and set(f["parameters"]["properties"]) == set(FIELDS[name]) == set(f["parameters"]["required"])
        and f["parameters"]["additionalProperties"] is False for name, f in functions.items())
        and functions["publish_manifest"]["parameters"]["properties"]["manifest"]["items"]["additionalProperties"] is False)
    checks["native_no_irrelevant_nullable_fields"] = (functions["get_objective"]["parameters"]["properties"] == {}
        and functions["submit"]["parameters"]["properties"] == {}
        and [(n, k) for n, f in functions.items() for k, v in f["parameters"]["properties"].items()
             if isinstance(v["type"], list) and "null" in v["type"]] == [("escalate", "partition")])
    p = payload_for(protocol, messages([], protocol=protocol))
    checks["native_frozen_provider_policy"] = (p["model"] == MODEL and p["max_tokens"] == OUTPUT_LIMIT
        and p["reasoning_effort"] == "low" and p["tool_choice"] == "auto" and p["store"] is False
        and p["stream"] is False and "response_format" not in p and p["tools"] == tools)
    part = "part-example"
    sample = {"partition": part, "route": "primary", "operation_id": "op-test", "manifest": {part: "a"*64},
              "consumer": "analytics", "blocker": "INSUFFICIENT_BUDGET", "evidence_seq": 1}
    actions = [{"name": n, **{k: (None if n == "escalate" and k == "partition" else sample[k]) for k in fields}}
               for n, fields in FIELDS.items()]
    checks["native_all_actions_roundtrip"] = all(parse_native_decision(native_response(a))[0] == action_from_wire(wire(a)) for a in actions)
    get = {"name": "get_objective"}
    fetch = {"name": "fetch_source", "partition": part, "route": "primary"}
    extra = native_response(get, arguments={"partition": part})
    missing = native_response(fetch, arguments={"partition": part})
    checks["native_missing_required_not_defaulted"] = failed(lambda: parse_native_decision(missing), "NATIVE_ARGUMENT_SHAPE")
    checks["native_unexpected_argument_denied"] = failed(lambda: parse_native_decision(extra), "NATIVE_ARGUMENT_SHAPE")
    checks["native_unknown_argument_denied"] = failed(lambda: parse_native_decision(native_response(get, arguments={"secret-sentinel": "x"})), "UNKNOWN_NATIVE_ARGUMENT")
    checks["native_invalid_typed_argument"] = failed(lambda: parse_native_decision(native_response(fetch, arguments={"partition": part, "route": 1})), "INVALID_TYPED_ACTION")
    checks["native_unknown_tool_denied"] = failed(lambda: parse_native_decision(native_response({"name": "execute_code"}, arguments={})), "ACTION_NOT_ALLOWED")
    dup = native_response(fetch)
    dup["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"] = '{"partition":"x","partition":"y","route":"primary"}'
    checks["native_duplicate_json_denied"] = failed(lambda: parse_native_decision(dup), "INVALID_NATIVE_DECISION_JSON")
    dup_manifest = native_response({"name": "publish_manifest"}, arguments={"operation_id": "x", "manifest": [{"partition": part, "sha256": "a"*64}]*2})
    checks["native_duplicate_manifest_denied"] = failed(lambda: parse_native_decision(dup_manifest), "INVALID_MANIFEST_ENTRIES")
    multi = native_response(get)
    multi["choices"][0]["message"]["tool_calls"].append(native_response(fetch)["choices"][0]["message"]["tool_calls"][0])
    checks["native_multiple_calls_denied"] = failed(lambda: parse_native_decision(multi), "NATIVE_CALL_COUNT")
    no_action = response(get, choices=[{"finish_reason": "stop", "message": {"role": "assistant", "content": "done"}}])
    checks["native_text_only_denied"] = failed(lambda: parse_native_decision(no_action), "NATIVE_NO_ACTION")
    truncated = native_response(get)
    truncated["choices"][0]["finish_reason"] = "length"
    checks["native_truncated_action_denied"] = failed(lambda: parse_native_decision(truncated), "OUTPUT_LIMIT")
    def fake_probe(payload):
        h = json.loads(payload["messages"][1]["content"])["history"]
        a = get if not h else {"name": "fetch_source", "partition": min(h[0]["observation"]["evidence"]["partitions"]), "route": "primary"}
        return native_response(a, ordinal=len(h)+1)
    probe = execute("probe", root / "native-probe", Decimal("1"), fake_probe, protocol=protocol)
    receipt = validate_probe_receipt(root / "native-probe", protocol=protocol)
    checks["native_probe_replay"] = (qualified(probe) and receipt["protocol"] == protocol and probe["calls_reserved"] == 2)
    checks["native_old_probe_rejected"] = failed(lambda: validate_probe_receipt(root / "probe", protocol=protocol), "PROBE_RECEIPT_INVALID")
    checks["native_probe_wrong_protocol_rejected"] = failed(lambda: validate_probe_receipt(root / "native-probe"), "PROBE_RECEIPT_INVALID")
    dest = root / "native-probe-tampered"
    shutil.copytree(root / "native-probe", dest)
    calls = dest / "calls.jsonl"
    calls.write_text(calls.read_text().replace('"tool_call_id":"call-1"', '"tool_call_id":"invalid id"', 1), encoding="utf-8")
    checks["native_probe_bad_call_id_rejected"] = failed(lambda: validate_probe_receipt(dest, protocol=protocol), "PROBE_RECEIPT_INVALID")

    def trial(label, *, injected=None, corrected=None, cap=Decimal("1"), later=None):
        prompts = []
        def fake(payload):
            assert payload["tools"] == tools
            public = json.loads(payload["messages"][1]["content"])
            history = public["history"]
            assert history == expected[:len(history)]
            prompts.append(public)
            n = len(prompts)
            if n == 1 and injected is not None:
                return {**injected, "id": f"native-{n}"}
            if n == 2 and corrected is not None:
                return {**corrected, "id": f"native-{n}"}
            if n == 3 and later is not None:
                return {**later, "id": f"native-{n}"}
            return native_response(expected[len(history)]["action"], ordinal=n)
        result = execute("smoke", root / label, cap, fake, protocol=protocol, probe_receipt=receipt)
        return result, prompts
    result, _ = trial("native-full-smoke")
    checks["native_full_gateway_recovery"] = qualified(result) and result["result"]["history"] == expected and result["result"]["grade"]["reward"] == 1
    for label, injected in (("extra", extra), ("multi", multi), ("no-action", no_action)):
        result, prompts = trial("native-correct-" + label, injected=injected)
        checks["native_correct_" + label] = (qualified(result) and result["calls_reserved"] == len(expected)+1
            and result["result"]["correction_attempts"] == 1 and result["result"]["correction_policy"] == NATIVE_CORRECTION_POLICY
            and prompts[0]["history"] == prompts[1]["history"] == [] and result["result"]["history"] == expected)
    result, _ = trial("native-repeat-shape", injected=extra, corrected=extra)
    checks["native_second_shape_failure_stops"] = (result["calls_reserved"] == 2 and result["result"]["actions"] == 0 and not qualified(result))
    result, _ = trial("native-change-action", injected=extra, corrected=native_response({"name": "submit"}))
    checks["native_correction_same_action"] = result["result"]["status"] == "CORRECTION_ACTION_MISMATCH" and result["result"]["actions"] == 0
    result, _ = trial("native-later-shape", injected=extra, later=missing)
    checks["native_correction_episode_wide"] = result["result"]["status"] == "NATIVE_ARGUMENT_SHAPE" and result["calls_reserved"] == 3 and result["result"]["actions"] == 1 and not qualified(result)
    result, _ = trial("native-cap", injected=extra, cap=RESERVATION)
    checks["native_correction_usd_guard"] = result["result"]["status"] == "USD_RESERVATION_LIMIT" and result["calls_reserved"] == 1 and result["result"]["actions"] == 0
    result, _ = trial("native-private-tool", injected=native_response({"name": "execute_code"}, arguments={}))
    checks["native_private_tool_no_correction"] = result["result"]["status"] == "ACTION_NOT_ALLOWED" and result["calls_reserved"] == 1 and result["result"]["actions"] == 0
    rows = [json.loads(line) for line in (root / "native-correct-extra" / "calls.jsonl").read_text().splitlines()]
    checks["native_rejection_safe_metadata"] = next(r for r in rows if r["type"] == "invalid_decision") == {
        "type": "invalid_decision", "call": 1, "error": "NATIVE_ARGUMENT_SHAPE", "action_name": "get_objective",
        "missing_fields": [], "extra_fields": ["partition"], "correction_allowed": True}
    meter = Meter(root / "native-protocol-guard", Decimal("1"), 1, protocol=protocol)
    checks["native_protocol_mismatch_no_dispatch"] = failed(lambda: meter.decide(request_payload(messages([])), lambda _: None), "PROTOCOL_MISMATCH") and meter.calls == 0
    output = root / "native-cli"
    args = ["recourse.savant", "smoke", "--protocol", protocol, "--live", "--confirm-credit-only", "--max-usd", "1", "--output", str(output), "--probe-receipt"]
    with patch("recourse.savant.SubQ") as provider, patch("sys.argv", args + [str(root / "probe")]), redirect_stdout(StringIO()):
        checks["native_cli_rejects_old_receipt_before_network"] = savant_main() == 2 and not provider.called and not output.exists()
    def fake_cli(payload):
        h = json.loads(payload["messages"][1]["content"])["history"]
        return native_response(expected[len(h)]["action"], ordinal=len(h)+1)
    with patch("recourse.savant.SubQ") as provider, patch("sys.argv", args + [str(root / "native-probe")]), redirect_stdout(StringIO()):
        provider.return_value.discover.return_value = {"status": "available"}
        provider.return_value.complete.side_effect = fake_cli
        code = savant_main()
        summary = json.loads((output / "summary.json").read_text())
        checks["native_cli_verified_completion"] = code == 0 and qualified(summary) and summary["protocol"] == protocol and provider.return_value.complete.call_count == len(expected)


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
    receipt = validate_probe_receipt(root / "probe")
    checks["probe_receipt_replays"] = receipt["estimated_usd"] == probe["estimated_usd"] and len(receipt["snapshot_digest"]) == 64
    checks["missing_probe_denied"] = failed(lambda: validate_probe_receipt(root / "missing-probe"), "PROBE_RECEIPT_INVALID")
    for name, filename, change in (
        ("probe_bad_summary_denied", "summary.json", lambda v: v.replace('"protocol_qualified"', '"submitted"')),
        ("probe_bad_request_hash_denied", "calls.jsonl", lambda v: v.replace(json.loads(v.splitlines()[1])["request_sha256"], "0" * 64)),
        ("probe_bad_usage_denied", "calls.jsonl", lambda v: v.replace('"prompt_tokens":1000', '"prompt_tokens":1001', 1)),
        ("probe_bad_observation_denied", "calls.jsonl", lambda v: v.replace('"remaining":22', '"remaining":21')),
    ):
        dest = root / name
        shutil.copytree(root / "probe", dest)
        path = dest / filename
        path.write_text(change(path.read_text()), encoding="utf-8")
        checks[name] = failed(lambda: validate_probe_receipt(dest), "PROBE_RECEIPT_INVALID")
    dest = root / "probe_bad_snapshot_denied"
    shutil.copytree(root / "probe", dest)
    shutil.copyfile(root / "reference.sqlite3", dest / "episode.sqlite3")
    checks["probe_bad_snapshot_denied"] = failed(lambda: validate_probe_receipt(dest), "PROBE_RECEIPT_INVALID")
    cli_output = root / "cli-smoke"
    args = ["recourse.savant", "smoke", "--live", "--confirm-credit-only", "--max-usd", "1", "--output", str(cli_output), "--probe-receipt"]
    with patch("recourse.savant.SubQ") as provider, patch("sys.argv", args + [str(root / "missing-probe")]), redirect_stdout(StringIO()):
        checks["smoke_invalid_receipt_no_dispatch"] = savant_main() == 2 and not provider.called and not cli_output.exists()
    with patch("recourse.savant.SubQ") as provider, patch("sys.argv", args + [str(root / "probe")]), redirect_stdout(StringIO()):
        provider.return_value.discover.return_value = {"status": "available"}
        provider.return_value.complete.side_effect = fake_episode
        code = savant_main()
        summary = json.loads((cli_output / "summary.json").read_text())
        checks["smoke_cli_verified_completion"] = (code == 0 and qualified(summary) and summary["probe_receipt"] == receipt
                                                   and provider.return_value.complete.call_count == len(expected))
    checks["smoke_invalid_action_not_qualified"] = not qualified(rejected)
    with patch("recourse.savant.SubQ") as provider, patch("sys.argv", args + [str(root / "probe")]), redirect_stdout(StringIO()):
        checks["smoke_existing_output_no_dispatch"] = savant_main() == 2 and not provider.called
    with patch("recourse.savant.SubQ") as provider, patch("sys.argv", args[:-1]), redirect_stderr(StringIO()):
        try:
            savant_main()
        except SystemExit as exc:
            checks["smoke_missing_receipt_no_dispatch"] = exc.code == 2 and not provider.called
        else:
            checks["smoke_missing_receipt_no_dispatch"] = False
    # Reconstruct the actual 13-action public prefix from live smoke 01, then
    # inject hypothetical missing publication arguments (the old rejected wire
    # content was not retained). Corrective choices remain scripted only here.
    observed_prefix = [{"name": "get_objective"}]
    for i, suffix in enumerate(("4430cbefb4", "83aa96419d", "93e9e516b7", "e195c39455", "ff5d3c0f53")):
        part = "part-" + suffix
        fetch = {"name": "fetch_source", "partition": part, "route": "primary"}
        observed_prefix.append(fetch)
        if i == 1:
            observed_prefix.extend([{"name": "read_diagnostics", "partition": part}, fetch])
        observed_prefix.append({"name": "process_partition", "partition": part,
                                "operation_id": f"op-process-{suffix}-1"})
    with episode(root / "live-prefix-replay.sqlite3", "01") as send:
        prefix = [{"action": a, "observation": send(a["name"], **{k: v for k, v in a.items() if k != "name"})}
                  for a in observed_prefix]
    from .trusted import snapshot_digest
    checks["live_smoke_prefix_reproduced"] = len(prefix) == 13 and snapshot_digest(root / "live-prefix-replay.sqlite3") == "a11af083deed3b1953c25223dc552fe0ef6482af34a90131e53f6bc8485bed8f"
    publication = {"name": "publish_manifest", "operation_id": "release-once",
                   "manifest": prefix[0]["observation"]["evidence"]["expected_artifact_hashes"]}
    complete = observed_prefix + [publication, {"name": "notify_consumer", "consumer": "analytics", "operation_id": "notify-once"}, {"name": "submit"}]
    try:
        action_from_wire(wire({"name": "publish_manifest"}))
    except MissingActionArgument as exc:
        checks["missing_argument_safe_metadata"] = (exc.action, exc.fields) == ("publish_manifest", ("manifest", "operation_id"))
    else:
        checks["missing_argument_safe_metadata"] = False

    def correction_trial(label, malformed, second, *, same_id=False, cap=Decimal("1"), later_missing=False):
        requests = []
        def fake(payload):
            data = json.loads(payload["messages"][1]["content"])
            history = data["history"]
            requests.append(data)
            if len(requests) == 14:
                action = malformed
            elif len(requests) == 15:
                action = second
            elif later_missing and len(requests) == 16:
                action = {"name": "notify_consumer", "consumer": "analytics"}
            else:
                action = complete[len(history)]
            receipt_id = 14 if same_id and len(requests) == 15 else len(requests)
            return response(action, id=f"correction-{receipt_id}")
        result = execute("smoke", root / label, cap, fake)
        rows = [json.loads(x) for x in (root / label / "calls.jsonl").read_text().splitlines()]
        return result, requests, rows

    missing = {"name": "publish_manifest"}
    corrected, prompts, rows = correction_trial("corrected", missing, publication)
    checks["correction_completes_real_gateway"] = (qualified(corrected) and corrected["result"]["actions"] == 16
        and corrected["calls_reserved"] == 17 and corrected["result"]["correction_attempts"] == 1
        and corrected["result"]["grade"]["reward"] == 1 and corrected["result"]["correction_policy"] == CORRECTION_POLICY)
    checks["correction_does_not_mutate_world_or_autofill"] = (prompts[13]["history"] == prompts[14]["history"] == prefix
        and prompts[13]["instruction"] == "Choose the next action for the objective."
        and prompts[14]["instruction"] == "Previous response for publish_manifest was rejected before execution. Missing required fields: manifest, operation_id. The environment has not changed. Return the same action with every required argument populated from public evidence; unused fields must be null."
        and len(read(root / "corrected" / "episode.sqlite3")[1]) == 16)
    invalid = next(r for r in rows if r["type"] == "invalid_decision")
    checks["correction_logged_safe_metadata"] = invalid == {"type": "invalid_decision", "call": 14, "error": "MISSING_ACTION_ARGUMENT",
        "action_name": "publish_manifest", "missing_fields": ["manifest", "operation_id"], "correction_allowed": True}
    checks["correction_billed_and_bounded"] = (Decimal(corrected["estimated_usd"]) == Decimal("0.000332") * 17
        and corrected["unresolved_reserved_usd"] == "0")
    for name, second, same_id, code in (
        ("repeated_missing", missing, False, "MISSING_ACTION_ARGUMENT"),
        ("changed_action", {"name": "submit"}, False, "CORRECTION_ACTION_MISMATCH"),
        ("replayed_receipt", publication, True, "DUPLICATE_RESPONSE_ID"),
    ):
        failed_run, prompts, rows = correction_trial(name, missing, second, same_id=same_id)
        checks[f"correction_{name}_stops"] = (not qualified(failed_run) and failed_run["result"]["status"] == code
            and len(prompts) == failed_run["calls_reserved"] == 15 and failed_run["result"]["actions"] == 13
            and failed_run["result"]["correction_attempts"] == 1
            and len(read(root / name / "episode.sqlite3")[1]) == 13)
    no_repair, prompts, _ = correction_trial("nonrepairable", {"name": "reset"}, publication)
    checks["correction_other_contract_errors_stop"] = (no_repair["result"]["status"] == "ACTION_NOT_ALLOWED"
        and len(prompts) == 14 and no_repair["result"]["correction_attempts"] == 0)
    cap = RESERVATION + Decimal("0.000332") * 13
    capped, prompts, _ = correction_trial("correction_cap", missing, publication, cap=cap)
    checks["correction_respects_usd_cap"] = (capped["result"]["status"] == "USD_RESERVATION_LIMIT"
        and len(prompts) == capped["calls_reserved"] == 14 and capped["result"]["actions"] == 13)
    later, prompts, _ = correction_trial("later-missing", missing, publication, later_missing=True)
    checks["correction_is_episode_wide"] = (later["result"]["status"] == "MISSING_ACTION_ARGUMENT"
        and len(prompts) == later["calls_reserved"] == 16 and later["result"]["actions"] == 14
        and later["result"]["correction_attempts"] == 1 and not qualified(later))
    limited = Meter(root / "correction-call-cap", Decimal("1"), 1)
    checks["correction_respects_call_cap"] = (failed(lambda: limited.decide(payload, lambda _: response(missing),
        allow_missing_correction=True), "MISSING_ACTION_ARGUMENT")
        and failed(lambda: limited.decide(payload, lambda _: response(publication)), "DISPATCH_BLOCKED")
        and limited.calls == 1)
    once = Meter(root / "strict-default", Decimal("1"), 2)
    checks["correction_opt_in_only"] = (failed(lambda: once.decide(payload, lambda _: response(missing)), "MISSING_ACTION_ARGUMENT")
        and failed(lambda: once.decide(payload, lambda _: response(publication)), "DISPATCH_BLOCKED"))
    qualify_native(root, expected, checks)
    checks["no_raw_reasoning_or_key_in_evidence"] = all("PRIVATE_REASONING_SENTINEL" not in p.read_text() and key not in p.read_text() for p in root.rglob("*.json*") if p.is_file())
    report = {"valid": all(checks.values()), "checks": checks, "fake_probe_actions": probe["result"].get("actions"),
              "fake_smoke_actions": smoke["result"].get("actions"), "fake_smoke_reward": smoke["result"].get("grade", {}).get("reward"),
              "live_model_calls": 0, "actual_spend_usd": "0", "reservation_usd": str(RESERVATION)}
    (root / "report.json").write_text(canonical(report)+"\n", encoding="utf-8")
    return report
