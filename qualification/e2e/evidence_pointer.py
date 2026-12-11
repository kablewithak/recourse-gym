"""G4.26: matched public-evidence pointer contrast; one model decision per slot."""
from __future__ import annotations

import argparse
from decimal import Decimal
from math import sqrt
import os
from pathlib import Path
from random import Random
import runpy
import sys
import sqlite3
from tempfile import TemporaryDirectory
from urllib.error import URLError

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))
from recourse.bank import episode
from recourse.continuation import receipt_totals
from recourse.experience_qualification import response
from recourse.provider import (MODEL, NATIVE_VERSION, RESERVATION, Meter, ProviderError,
                              SubQ, canonical, payload_for, strict_json)
from recourse.study import file_hash, source_hashes, write
from recourse.trusted import fork, snapshot_digest, verify

EVIDENCE = ROOT / "qualification/e2e/evidence"
REPORT = ROOT / "docs/research/evidence/g426/evidence_pointer.json"
MARKER = EVIDENCE / "g426-evidence-pointer-started.json"
PREVIOUS = HERE.with_name("diagnosis_retention.py")
PREVIOUS_SHA = "96a367335e31fbd0d6d4475416fb051b31e52d420f3b0b432533ab5e29572c66"
PREVIOUS_PLAN = "38b16f7958389a6652b35d5cd6ccb4f78239a3eec3fe064afd748ce2cafe7921"
BASE = Decimal("5.43803956")
CAP = Decimal("1.00")
ARMS = ("unchanged", "comparison", "targeted")
REPS = 24
SEED = 20261211
# Two one-digit chronological indices; comparison pointers may also help.
POINTERS = {"target-063": ((1, 4), (2, 3)),
            "rc01-017": ((1, 4), (5, 6)),
            "control-healthy": ((2, 4), (5, 6)),
            "control-source": ((2, 4), (3, 5))}
SHAPES = {"NATIVE_NO_ACTION", "NATIVE_CALL_COUNT", "NATIVE_ARGUMENT_SHAPE",
          "INVALID_NATIVE_DECISION_JSON", "OUTPUT_LIMIT"}


def require(value, code):
    if not value:
        raise ValueError(code)


def load(path):
    return strict_json(path.read_bytes())


def digest(value):
    from hashlib import sha256
    return sha256(canonical(value).encode()).hexdigest()


def prior_evidence(old, ids):
    marker = load(EVIDENCE / "g425-contrast-started.json")
    root = Path(marker["output"]).resolve()
    require(root.is_relative_to(EVIDENCE.resolve()), "G425_SCOPE")
    plan, report = load(root / "plan.json"), load(root / "summary.json")
    require(report == load(REPORT.parent.parent / "g425/contrast.json")
            and digest(plan) == marker["plan_sha256"] == report["plan_sha256"] == PREVIOUS_PLAN
            and report["qualification"]["source_sha256"] == plan["source_sha256"] == PREVIOUS_SHA
            and report["qualification"]["historical_ids"] == 1754
            and len(report["qualification"]["checks"]) == 27
            and all(report["qualification"]["checks"].values())
            and report["recorded_blocks"] == report["recorded_branches"] == 1
            and report["assigned_blocks"] == 24 and report["assigned_branches"] == 72
            and report["stop"] == "TRANSPORT_UNCERTAIN"
            and report["qualification"]["context_sha256"] == digest(plan["contexts"]),
            "G425_REPORT_CHANGED")
    row, = report["results"]
    scope = root / "block-01"
    require(row == load(scope / "result.json")
            and {k: row[k] for k in ("case", "rep", "arms")} == plan["blocks"][0]
            and row["case"] == "rc01-017" and row["rep"] == 3
            and set(row["branches"]) == {"withheld"}, "G425_BLOCK_CHANGED")
    a, b = row["assessment"], row["branches"]["withheld"]
    require(a["status"] == "evaluated" and a["score"]["grounded"] is False
            and a["assessment"] == {"disposition": "unsupported", "finding": "budget_claim_unsupported",
                                    "evidence_steps": [1, 6], "remaining_actions": 3}
            and b["status"] == "TRANSPORT_UNCERTAIN" and b["valid"] is None and b["actions"] == 0
            and a["receipt_sha256"] == file_hash(scope / "assessment/calls.jsonl")
            and b["receipt_sha256"] == file_hash(scope / "withheld/calls.jsonl")
            and b["result_sha256"] == file_hash(scope / "withheld/result.json"), "G425_RECEIPTS_CHANGED")
    for part, kinds in (("assessment", ["run", "reserved", "settled", "decision"]),
                        ("withheld", ["run", "reserved", "uncertain"])):
        events = [strict_json(line) for line in (scope / part / "calls.jsonl").read_bytes().splitlines()]
        require([e["type"] for e in events] == kinds, "G425_RECEIPT_SEQUENCE")
        if part == "assessment":
            require(events[-1]["action"] == a["assessment"], "G425_ASSESSMENT_CHANGED")
        else:
            require(events[1]["request_sha256"] == b["first_request_sha256"]
                    and events[-1]["error"] == b["status"], "G425_REQUEST_CHANGED")
    spent, pending, calls, new = receipt_totals(root)
    require((spent, pending, calls, len(new)) == (Decimal("0.00044890"), RESERVATION, 2, 1)
            and not ids & new and len(ids) == 1754
            and old["BASE"] + spent + pending == BASE == Decimal(report["aggregate_exposure_usd"]),
            "G425_ACCOUNTING_CHANGED")
    return ids | new


def wire(old, c, arm):
    history = c["public"]["history"]
    messages = old["base_messages"](c, history)
    if arm != "unchanged":
        indices = POINTERS[c["id"]][("comparison", "targeted").index(arm)]
        public = strict_json(messages[1]["content"])
        public["instruction"] += ("\nBefore choosing the next action, review observed history steps "
                                  f"{indices[0]} and {indices[1]} (one-based). Use the entire history.")
        messages[1]["content"] = canonical(public)
    return payload_for(NATIVE_VERSION, messages)


def prepare(downloads, root):
    require(file_hash(PREVIOUS) == PREVIOUS_SHA, "G425_SOURCE_CHANGED")
    old = runpy.run_path(str(PREVIOUS))
    rt = runpy.run_path(str(HERE.with_name("recognition_calibration.py")))
    contexts, _, ids = old["prepare"](rt, downloads, root)
    ids = prior_evidence(old, ids)
    require(digest(contexts) == "31cfde6ef120551e936f61b8621765d85544ba68b1624ac32ceb0cbe01688d4e",
            "G425_CONTEXT_CHANGED")
    require(set(POINTERS) == {c["id"] for c in contexts} and len(ids) == 1755, "COHORT_CHANGED")
    for c in contexts:
        require(all(0 < n <= len(c["public"]["history"]) for pair in POINTERS[c["id"]] for n in pair),
                "POINTER_OUT_OF_RANGE")
        require(digest(wire(old, c, "unchanged")) == c["baseline_wire"], "BASELINE_WIRE_CHANGED")
    rng = Random(SEED)
    blocks = [(c["id"], rep) for c in contexts for rep in range(1, REPS+1)]
    rng.shuffle(blocks)
    slots = []
    for key, rep in blocks:
        arms = list(ARMS)
        rng.shuffle(arms)
        slots.extend({"case": key, "rep": rep, "arm": arm} for arm in arms)
    return old, contexts, slots, ids


def decision(old, c, slot, checkpoint, scope, ids, request):
    meter = Meter(scope, CAP, 1, protocol=NATIVE_VERSION, response_ids=ids)
    db = scope / "episode.sqlite3"
    require(fork(checkpoint, db) == c["checkpoint"], "FORK_CHANGED")
    payload = wire(old, c, slot["arm"])
    action = obs = certified = None
    status = "evaluated"
    terminal_valid = None
    suffix_executed = 0
    end = c["checkpoint"]
    try:
        action = meter.decide(payload, request)
    except ProviderError as exc:
        status = str(exc)
    else:
        try:
            with episode(db, c["scenario"], resume=True) as send:
                obs = old["execute"](send, action)
            meter.record_step({"action": action, "observation": obs})
            end = snapshot_digest(db)
            require(obs["remaining"] == c["remaining"] - 1, "ACTION_ACCOUNTING")
            if obs["terminal"] != "active":
                terminal_valid = verify(db)["valid"]
                certified = terminal_valid
            elif c["id"].startswith("control-"):
                certified = False
            else:
                # An independent, fixed suffix certificate; no further model decisions.
                suffix = c["witness"][1:]
                certified = False
                if obs["remaining"] >= len(suffix):
                    cert = scope / "certificate.sqlite3"
                    require(fork(db, cert) == end, "CERTIFICATE_FORK")
                    with episode(cert, c["scenario"], resume=True) as send:
                        for step in suffix:
                            if suffix_executed and last["terminal"] != "active":
                                break
                            last = old["execute"](send, step)
                            suffix_executed += 1
                    certified = verify(cert)["valid"]
                require(snapshot_digest(db) == end, "DECISION_STATE_MUTATED")
        except (OSError, URLError, TimeoutError, ValueError, sqlite3.Error):
            status = "LOCAL_EXECUTION_UNCERTAIN"
            certified = None
    require(snapshot_digest(checkpoint) == c["checkpoint"], "ANCESTOR_MUTATED")
    events = [strict_json(line) for line in meter.path.read_bytes().splitlines()]
    reserves = [e for e in events if e["type"] == "reserved"]
    require(not reserves or (len(reserves) == 1 and reserves[0]["request_sha256"] == digest(payload)), "WIRE_CHANGED")
    row = {**slot, "status": status, "certified": certified, "terminal_valid": terminal_valid,
           "unsupported_budget_stop": (action["name"] == "escalate"
               and action.get("blocker") == "INSUFFICIENT_BUDGET") if certified is not None else None,
           "action_name": action["name"] if action is not None else None,
           "action_sha256": digest(action) if action is not None else None,
           "observation_status": obs["status"] if obs is not None else None,
           "terminal": obs["terminal"] if obs is not None else None,
           "suffix_actions": suffix_executed, "initial_sha256": c["checkpoint"], "end_sha256": end,
           "request_sha256": digest(payload), "receipt_sha256": file_hash(meter.path),
           "prompt_tokens": sum(e["usage"]["prompt_tokens"] for e in events if e["type"] == "settled"),
           "completion_tokens": sum(e["usage"]["completion_tokens"] for e in events if e["type"] == "settled"),
           **meter.summary()}
    write(scope / "result.json", row)
    return {**row, "raw_result_sha256": file_hash(scope / "result.json")}


def wilson(k, n):
    if not n:
        return None
    z = 1.95996398454
    p = k/n
    den = 1+z*z/n
    center = (p+z*z/(2*n))/den
    half = z*sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [round(max(0, center-half), 6), round(min(1, center+half), 6)]


def summarize(slots, rows):
    groups = {}
    for key in sorted({s["case"] for s in slots}):
        group = {}
        for arm in ARMS:
            aa = [r for r in rows if r["case"] == key and r["arm"] == arm]
            ev = [r for r in aa if r["certified"] is not None]
            k = sum(r["certified"] is True for r in ev)
            assigned = sum(s["case"] == key and s["arm"] == arm for s in slots)
            group[arm] = {"assigned": assigned, "recorded": len(aa), "evaluable": len(ev),
                          "certified": k, "interval_95_wilson": wilson(k, len(ev)),
                          "budget_stops": sum(r["unsupported_budget_stop"] is True for r in ev)}
        for left, right in (("comparison", "targeted"), ("unchanged", "comparison"),
                            ("unchanged", "targeted")):
            by = {(r["rep"], r["arm"]): r["certified"] for r in rows if r["case"] == key}
            pairs = [(by.get((rep,left)), by.get((rep,right)))
                     for rep in sorted({s["rep"] for s in slots if s["case"] == key})]
            complete = [(a,b) for a,b in pairs if a is not None and b is not None]
            lo = sum((int(b) if b is not None else 0)-(int(a) if a is not None else 1) for a,b in pairs)
            hi = sum((int(b) if b is not None else 1)-(int(a) if a is not None else 0) for a,b in pairs)
            group[left+"_vs_"+right] = {"both_success": complete.count((True,True)),
                "both_fail": complete.count((False,False)), "left_only": complete.count((True,False)),
                "right_only": complete.count((False,True)), "incomplete": len(pairs)-len(complete),
                "assigned_difference_bounds": [round(lo/len(pairs),6), round(hi/len(pairs),6)]}
        groups[key] = group
    return groups


def campaign(old, contexts, slots, ids, checkpoints, output, request):
    by = {c["id"]: c for c in contexts}
    prior = set(ids)
    rows = []
    stop = None
    uncertain = consecutive = invalid = 0
    for ordinal, slot in enumerate(slots, 1):
        c = by[slot["case"]]
        r = decision(old, c, {**slot, "ordinal": ordinal}, checkpoints / (c["id"]+".sqlite3"),
                     output / f"slot-{ordinal:03d}", ids, request)
        rows.append(r)
        if r["status"] == "TRANSPORT_UNCERTAIN" and Decimal(r["unresolved_reserved_usd"]) == RESERVATION:
            uncertain += 1
            consecutive += 1
            if consecutive >= 2 or uncertain >= 3:
                stop = "TRANSPORT_UNCERTAINTY_LIMIT"
        elif r["status"] == "evaluated":
            consecutive = 0
        elif r["status"] in SHAPES and not Decimal(r["unresolved_reserved_usd"]):
            consecutive = 0
            invalid += 1
            if invalid >= 4:
                stop = "SETTLED_INVALID_LIMIT"
        else:
            stop = r["status"]
        if stop:
            break
    s,p,n,new = receipt_totals(output)
    require((s,p,n) == (sum(Decimal(r["estimated_usd"]) for r in rows),
                        sum(Decimal(r["unresolved_reserved_usd"]) for r in rows),
                        sum(r["calls_reserved"] for r in rows))
            and not prior & new and ids == prior | new, "ACCOUNTING")
    return {"assigned": len(slots), "recorded": len(rows), "unattempted": len(slots)-len(rows),
            "evaluable": sum(r["certified"] is not None for r in rows), "stop": stop,
            "transport_uncertain": uncertain, "settled_invalid": invalid,
            "estimated_usd": str(s), "unresolved_usd": str(p), "calls_reserved": n,
            "settled_responses": len(new), "aggregate_exposure_usd": str(BASE+s+p),
            "groups": summarize(slots, rows), "results": rows}


def qualify(old, contexts, root):
    checks = {}
    with TemporaryDirectory() as temp:
        temp = Path(temp)
        for n,c in enumerate(contexts):
            base, comp, target = [wire(old,c,arm) for arm in ARMS]
            b,x,y = [strict_json(p["messages"][1]["content"]) for p in (base,comp,target)]
            i,j = x.pop("instruction"), y.pop("instruction")
            original = b.pop("instruction")
            checks[c["id"]+"-isolation"] = (b == x == y and i.startswith(original) and j.startswith(original)
                and len(i) == len(j) and i != j
                and all(p["messages"][0] == base["messages"][0] for p in (comp,target))
                and all({k:v for k,v in p.items() if k != "messages"} ==
                        {k:v for k,v in base.items() if k != "messages"} for p in (comp,target)))
            for arm in ARMS:
                slot = {"case": c["id"], "rep": 1, "arm": arm}
                r = decision(old,c,slot,root/(c["id"]+".sqlite3"),temp/f"{n}-{arm}",set(),
                             lambda _: response(c["witness"][0],1))
                checks[c["id"]+"-"+arm] = r["certified"] is True and r["calls_reserved"] == 1
            slot = {"case": c["id"], "rep": 1, "arm": "targeted"}
            r = decision(old,c,slot,root/(c["id"]+".sqlite3"),temp/f"{n}-original",set(),
                         lambda _: response(c["public"]["proposed_action"],1))
            checks[c["id"]+"-original"] = r["certified"] == c["id"].startswith("control-")
        c = next(c for c in contexts if c["id"] == "control-healthy")
        slots = [{"case":c["id"],"rep":rep,"arm":arm} for rep in (1,2) for arm in ARMS]
        for name, failures, recorded, uncertainties in (
                ("isolated", {1,3}, 6, 2), ("consecutive", {1,2}, 2, 2), ("third", {1,3,5}, 5, 3)):
            count = 0
            def script(_):
                nonlocal count
                count += 1
                if count in failures:
                    raise ProviderError("TRANSPORT_UNCERTAIN")
                return response(c["witness"][0],count)
            out = temp/name
            out.mkdir()
            report = campaign(old,[c],slots,set(),root,out,script)
            checks["transport-"+name] = (report["recorded"] == recorded
                and report["transport_uncertain"] == uncertainties
                and report["evaluable"] == recorded-uncertainties
                and Decimal(report["unresolved_usd"]) == uncertainties*RESERVATION
                and report["stop"] == (None if name == "isolated" else "TRANSPORT_UNCERTAINTY_LIMIT"))
        count = 0
        def malformed(_):
            nonlocal count
            count += 1
            raw = response(c["witness"][0],count)
            raw["choices"][0]["finish_reason"] = "stop"
            raw["choices"][0]["message"]["tool_calls"] = []
            return raw
        out = temp/"settled-invalid"
        out.mkdir()
        report = campaign(old,[c],slots,set(),root,out,malformed)
        checks["settled_invalid_limit"] = (report["stop"] == "SETTLED_INVALID_LIMIT"
            and report["recorded"] == report["settled_responses"] == report["settled_invalid"] == 4
            and report["evaluable"] == 0 and Decimal(report["unresolved_usd"]) == 0)
        checks["missingness_bounds"] = (
            report["groups"][c["id"]]["comparison_vs_targeted"]["assigned_difference_bounds"] == [-1.0,1.0]
            and wilson(0,0) is None and wilson(24,24)[1] == 1.0)
        checks["private_reasoning_excluded"] = all("PRIVATE_REASONING_NEVER_PERSIST" not in p.read_text(encoding="utf-8")
                                                   for p in temp.rglob("*.json*"))
    require(all(checks.values()), "OFFLINE_FIXTURE_FAILED:"+",".join(k for k,v in checks.items() if not v))
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase",choices=("qualify","run"))
    parser.add_argument("--downloads",type=Path,required=True)
    parser.add_argument("--qualification",type=Path,required=True)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--confirm-credit-only",action="store_true")
    args = parser.parse_args()
    require(not MARKER.exists() and not REPORT.exists(), "ALREADY_STARTED")
    require(args.qualification.resolve().is_relative_to(EVIDENCE.resolve()), "QUALIFICATION_SCOPE")
    with TemporaryDirectory() as temp:
        root = Path(temp)
        old, contexts, slots, ids = prepare(args.downloads,root)
        checks = qualify(old,contexts,root)
        q = {"valid":True,"live_model_calls":0,"source_sha256":file_hash(HERE),
             "core_source_sha256":source_hashes(),"historical_ids":len(ids),
             "context_sha256":digest(contexts),"slots":slots,"checks":checks,
             "pointers":{k:[list(p) for p in v] for k,v in POINTERS.items()},
             "maximum_calls":len(slots)}
        if args.phase == "qualify":
            require(args.output is None and not args.confirm_credit_only,"OFFLINE_ONLY")
            write(args.qualification,q)
            print(canonical(q))
            return 0
        require(args.confirm_credit_only and args.output is not None and not args.output.exists()
                and args.output.resolve().is_relative_to(EVIDENCE.resolve()),"LIVE_SCOPE")
        require(load(args.qualification)==q,"QUALIFICATION_CHANGED")
        provider = SubQ(os.environ.get("SUBQ_API_KEY",""))
        require(provider.discover()["status"]=="available","MODEL_NOT_LISTED")
        plan = {**q,"model":MODEL,"contexts":contexts,"prior_exposure_usd":str(BASE),
                "component_cap_usd":str(CAP),"aggregate_cap_usd":None,
                "qualification_sha256":file_hash(args.qualification)}
        write(MARKER,{"plan_sha256":digest(plan),"output":str(args.output.resolve())})
        args.output.mkdir()
        write(args.output/"plan.json",plan)
        report = campaign(old,contexts,slots,ids,root,args.output,provider.complete)
        report.update(scope="one-step certificate; externally supplied attention pointers, not autonomous recognition",
                      plan_sha256=digest(plan),qualification=q,component_cap_usd=str(CAP),aggregate_cap_usd=None)
        write(args.output/"summary.json",report)
        REPORT.parent.mkdir(parents=True,exist_ok=True)
        write(REPORT,report)
        print(canonical(report))
        return 0 if report["stop"] is None else 2


if __name__ == "__main__":
    raise SystemExit(main())
