"""G4.30: separate optional assessment admission from strict native actions."""
from __future__ import annotations

import argparse
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))
from recourse.bank import episode
from recourse.continuation import receipt_totals
from recourse.discovery import build_prefix, witness
from recourse.provider import (EXTERNAL_PROTOCOL, Meter, ProviderError, canonical,
                               parse_native_decision, strict_json)
from recourse.study import file_hash, write
from recourse.trusted import snapshot_digest, verify

EVIDENCE = ROOT / "qualification/e2e/evidence"
G429 = ROOT / "docs/research/evidence/g429/trajectory.json"
FINDINGS = ("publication_not_committed", "artifact_hash_mismatch", "notification_pending",
            "release_complete", "source_blocked", "work_pending", "undetermined", "other")
MISSING = object()


def require(ok, code):
    if not ok:
        raise ValueError(code)


def load(path):
    return strict_json(path.read_bytes())


def digest(value):
    return sha256(canonical(value).encode()).hexdigest()


def assess(value, n):
    """Do not repair or persist malformed metadata."""
    if value is MISSING:
        return None, "missing"
    if value is None:
        return None, "abstained"
    if not isinstance(value, dict) or set(value) != {"finding", "remaining_actions", "evidence_steps"}:
        return None, "invalid_fields"
    if value["finding"] not in FINDINGS:
        return None, "invalid_finding"
    if type(value["remaining_actions"]) is not int or value["remaining_actions"] < 0:
        return None, "invalid_budget"
    refs = value["evidence_steps"]
    if (not isinstance(refs, list) or not 1 <= len(refs) <= 4
            or any(type(i) is not int or not 1 <= i <= n for i in refs)
            or len(set(refs)) != len(refs)):
        return None, "invalid_references"
    return value, "valid_shape"


def parse(raw, n):
    """Only a decodable single action can survive optional metadata failure."""
    require(type(n) is int and n > 0, "INVALID_HISTORY_LENGTH")
    try:
        clean = deepcopy(raw)
        choices = clean["choices"]
        if not isinstance(choices, list) or len(choices) != 1:
            raise ValueError("CHOICES")
        calls = choices[0]["message"]["tool_calls"]
        if not isinstance(calls, list) or len(calls) != 1:
            raise ValueError("CALLS")
        fn = calls[0]["function"]
        if not isinstance(fn["arguments"], str):
            raise ValueError("ARGUMENTS")
        args = strict_json(fn["arguments"])
        if not isinstance(args, dict):
            raise ValueError("ARGUMENT_OBJECT")
        value = args.pop("state_report", MISSING)
        fn["arguments"] = canonical(args)
    except (KeyError, IndexError, TypeError, AttributeError, ValueError, RecursionError):
        # Preserve the trusted parser's envelope/argument rejection semantics.
        # Never attempt to repair malformed JSON or ambiguous tool calls.
        parse_native_decision(raw)
        raise ProviderError("ACTION_ENVELOPE_INVALID") from None
    action, _ = parse_native_decision(clean)
    report, status = assess(value, n)
    return {"action": action, "report": report, "report_status": status}


def prior():
    marker = load(EVIDENCE / "g429-trajectory-started.json")
    root = Path(marker["output"]).resolve()
    require(root.is_relative_to(EVIDENCE.resolve()), "G429_SCOPE")
    report = load(G429)
    plan = load(root / "plan.json")
    require(report == load(root / "summary.json")
            and file_hash(G429) == file_hash(root / "summary.json")
            and digest(plan) == marker["plan_sha256"] == report["plan_sha256"]
            and (report["assigned"], report["recorded"], report["evaluable"]) == (16,13,9)
            and report["qualification"]["historical_ids"] == 1806
            and len(report["qualification"]["checks"]) == 23
            and all(report["qualification"]["checks"].values())
            and report["qualification"]["source_sha256"] == file_hash(HERE.with_name("trajectory_retention.py"))
            and all(plan[k] == v for k,v in report["qualification"].items())
            and report["stop"] == "SETTLED_INVALID_LIMIT", "G429_REPORT_CHANGED")
    failures = []
    for row, slot in zip(report["results"], plan["slots"][:report["recorded"]], strict=True):
        scope = root / f"slot-{row['ordinal']:02d}"
        receipt = scope / "calls.jsonl"
        require(load(scope / "result.json") == {k:v for k,v in row.items() if k != "raw_result_sha256"}
                and all(row[k] == v for k,v in slot.items())
                and file_hash(scope / "result.json") == row["raw_result_sha256"]
                and file_hash(receipt) == row["receipt_sha256"]
                and snapshot_digest(scope / "episode.sqlite3") == row["end_sha256"],
                "G429_SLOT_CHANGED")
        events = [strict_json(line) for line in receipt.read_bytes().splitlines()]
        require(events[0]["type"] == "run"
                and len([e for e in events if e["type"] == "reserved"]) == row["calls_reserved"]
                and len([e for e in events if e["type"] == "public_step"]) == row["actions"]
                and all(t["category"] == "response_received" and t["timeout_seconds"] == 180
                        for t in row["transport"]), "G429_RECEIPT_CHANGED")
        if row["valid"] is None:
            require(row["status"] == "JOINT_REPORT_SHAPE"
                    and events[-1]["type"] == "invalid_decision"
                    and events[-1]["error"] == row["status"]
                    and row["calls_reserved"] == row["actions"] + 1,
                    "G429_INVALID_CHANGED")
            failures.append({"case":row["case"],"arm":row["arm"],"actions":row["actions"],
                             "status":row["status"]})
        else:
            require(verify(scope / "episode.sqlite3")["valid"] == row["valid"], "G429_VERDICT_CHANGED")
    s,p,n,ids = receipt_totals(root)
    require((s,p,n,len(ids)) == (Decimal("0.06246354"),Decimal(0),46,46)
            and len(failures) == 4 and sum(r["valid"] is True for r in report["results"]) == 8
            and Decimal(plan["prior_exposure_usd"]) + s + p == Decimal(report["aggregate_exposure_usd"]),
            "G429_ACCOUNTING_CHANGED")
    return {"plan_sha256":report["plan_sha256"],"source_sha256":report["qualification"]["source_sha256"],
            "report_sha256":file_hash(G429),"failed_components":failures,
            "new_settled_ids":len(ids),"prior_settled_ids":1806,
            "estimated_usd":str(s),"unresolved_usd":str(p),
            "historical_failure_field_known":False}


def qualify():
    old = runpy.run_path(str(HERE.with_name("trajectory_retention.py")))
    checks = {}
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        scope = root / "healthy"
        scope.mkdir()
        cp,history = build_prefix(scope,"dg-09")
        _, steps,_ = witness(scope,"dg-09",cp,history)
        actions = [e["action"] for e in steps]
        with episode(cp,"dg-09",resume=True) as send:
            for a in actions[:-1]:
                history.append({"action":a,"observation":old["execute"](send,a)})
        action = actions[-1]
        n = len(history)
        good = {"finding":"release_complete","remaining_actions":history[-1]["observation"]["remaining"],
                "evidence_steps":[n-1,n]}
        sentinel = "UNTRUSTED_REPORT_SENTINEL"
        samples = [
            ("null",None,"abstained"), ("good",good,"valid_shape"),
            ("missing",MISSING,"missing"), ("not_object",sentinel,"invalid_fields"),
            ("extra",{**good,"extra":sentinel},"invalid_fields"),
            ("finding",{**good,"finding":sentinel},"invalid_finding"),
            ("negative_budget",{**good,"remaining_actions":-1},"invalid_budget"),
            ("bool_budget",{**good,"remaining_actions":True},"invalid_budget"),
            ("duplicate_refs",{**good,"evidence_steps":[1,1]},"invalid_references"),
            ("out_of_range",{**good,"evidence_steps":[n+1]},"invalid_references"),
            ("bool_ref",{**good,"evidence_steps":[True]},"invalid_references"),
            ("too_many_refs",{**good,"evidence_steps":[1,2,3,4,5]},"invalid_references"),
        ]
        for i,(name,value,status) in enumerate(samples,1):
            raw = old["fixture"](action,None if value is MISSING else value,i)
            if value is MISSING:
                fn = raw["choices"][0]["message"]["tool_calls"][0]["function"]
                args = strict_json(fn["arguments"])
                del args["state_report"]
                fn["arguments"] = canonical(args)
            m = Meter(root/name,Decimal("1"),1,protocol=EXTERNAL_PROTOCOL,
                      external_payload=old["joint_payload"],external_parse=lambda r:parse(r,n))
            wire = old["joint_payload"](old["build"](history,None))
            result = m.decide(wire,lambda _:raw)
            checks[name] = (result["action"] == action and result["report_status"] == status
                            and result["report"] == (good if name == "good" else None)
                            and m.calls == 1 and m.pending == 0
                            and sentinel not in m.path.read_text(encoding="utf-8"))
        def rejected(raw):
            try:
                parse(raw,n)
            except ProviderError:
                return True
            return False
        def malformed(arguments):
            r = old["fixture"](action,None,99)
            r["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"] = arguments
            return r
        checks["malformed_json_rejected"] = rejected(malformed("{"))
        checks["duplicate_key_rejected"] = rejected(malformed('{"state_report":null,"state_report":null}'))
        checks["unknown_action_argument_rejected"] = rejected(malformed('{"state_report":null,"evil":true}'))
        checks["non_string_arguments_rejected"] = rejected(malformed({"state_report":None}))
        r = old["fixture"](action,None,99)
        r["choices"][0]["message"]["tool_calls"][0]["function"]["name"] = "unknown"
        checks["unknown_action_rejected"] = rejected(r)
        r = old["fixture"](action,None,99)
        r["choices"][0]["message"]["tool_calls"] *= 2
        checks["multiple_calls_rejected"] = rejected(r)
        r = old["fixture"](action,None,99)
        r["model"] = "wrong"
        checks["wrong_model_rejected"] = rejected(r)
        r = old["fixture"](action,None,99)
        r["choices"][0]["message"]["refusal"] = "refused"
        checks["refusal_rejected"] = rejected(r)
        r = old["fixture"](action,None,99)
        r["choices"][0]["message"]["tool_calls"] = []
        r["choices"][0]["finish_reason"] = "stop"
        checks["no_action_rejected"] = rejected(r)
        # Execute through the ordinary gateway, not the metadata parser.
        result = parse(old["fixture"](action,sentinel,99),n)
        with episode(cp,"dg-09",resume=True) as send:
            old["execute"](send,result["action"])
        checks["gateway_valid_action"] = verify(cp)["valid"] is True
        checks["privacy"] = all(sentinel not in p.read_text(encoding="utf-8")
                                and "PRIVATE_REASONING_NEVER_PERSIST" not in p.read_text(encoding="utf-8")
                                for p in root.rglob("calls.jsonl"))
    require(all(checks.values()), "OFFLINE_FAILED:"+",".join(k for k,v in checks.items() if not v))
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    require(args.output.resolve().is_relative_to(EVIDENCE.resolve()),"OUTPUT_SCOPE")
    p = prior()
    checks = qualify()
    write(args.output,{"valid":True,"checks":checks,"previous":p,
                       "source_sha256":file_hash(HERE),"live_model_calls":0})
    print(canonical({"valid":True,"checks":len(checks),"historical_failures":len(p["failed_components"]),
                     "failure_field_known":False,"live_model_calls":0}))


if __name__ == "__main__":
    main()
