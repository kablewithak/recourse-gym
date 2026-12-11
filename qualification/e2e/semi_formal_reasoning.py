"""G4.32: matched semi-formal public-evidence forecasts, full continuations."""
from __future__ import annotations

import argparse
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
import os
from pathlib import Path
from random import Random
import runpy
import sqlite3
import sys
from tempfile import TemporaryDirectory
from urllib.error import URLError

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))
from recourse.bank import episode
from recourse.continuation import receipt_totals
from recourse.discovery import build_prefix, witness
from recourse.provider import (EXTERNAL_PROTOCOL, FIELDS, MODEL, NATIVE_VERSION,
                               Meter, ProviderError, RESERVATION, canonical, strict_json)
from recourse.savant import messages
from recourse.study import file_hash, source_hashes, write
from recourse.trusted import fork, snapshot_digest, verify

EVIDENCE = ROOT / "qualification/e2e/evidence"
REPORT = ROOT / "docs/research/evidence/g432/semi_formal.json"
MARKER = EVIDENCE / "g432-semi-formal-started.json"
PREVIOUS = HERE.with_name("review_selection.py")
PREVIOUS_SHA = "9a55ef209efaa4e6611ae1bfc574e9fa8a1901c0ba9fcbe7b65525610005ade5"
PREVIOUS_PLAN = "96f04536be3a05489e652fdcaec0c9342024e9c8d3d5a403628bfa0a143c5327"
BOUNDARY_SHA = "cb4dcc7d0aa361ec1984a3ba93bcc96090fa43fe9e6f4c59fb2f947dd007cc59"
BASE = Decimal("7.72735090")
CAP = Decimal("1.00")
CASES = ("dg-02", "dg-03", "dg-04", "dg-08")
ARMS = ("standard", "semi_formal")
REPS = 2
SEED = 20261215
RUBRIC = {
    "dg-02": ("artifact_hash_mismatch", (1,4)),
    "dg-03": ("artifact_hash_mismatch", (1,2)),
    "dg-04": ("source_blocked", (1,2)),
    "dg-08": ("work_pending", (1,2)),
}
STATUSES = ("success", "rejected", "unknown", "committed", "failed", "in_progress")
TERMINALS = ("active", "submitted", "escalated", "budget_exhausted")
RELATIONS = ("less_suitable", "also_viable", "more_suitable", "uncertain")
ALTERNATIVES = (*FIELDS, "none")
MISSING = object()
SHAPES = {"NATIVE_NO_ACTION","NATIVE_CALL_COUNT","NATIVE_ARGUMENT_SHAPE",
          "INVALID_NATIVE_DECISION_JSON","MISSING_ACTION_ARGUMENT","OUTPUT_LIMIT",
          "ACTION_ENVELOPE_INVALID","UNKNOWN_NATIVE_ARGUMENT","UNEXPECTED_FINISH_REASON",
          "INVALID_TYPED_ACTION","INVALID_MANIFEST_ENTRIES","INVALID_NATIVE_ARGUMENTS"}

def require(ok, code):
    if not ok:
        raise ValueError(code)

def load(path):
    return strict_json(path.read_bytes())

def digest(value):
    return sha256(canonical(value).encode()).hexdigest()

def historical(downloads, root):
    require(file_hash(PREVIOUS)==PREVIOUS_SHA,"G431_SOURCE_CHANGED")
    prior=runpy.run_path(str(PREVIOUS))
    old,boundary,transport,ids,bc=prior["historical"](downloads,root)
    require(file_hash(HERE.with_name("optional_assessment_boundary.py"))==BOUNDARY_SHA,"BOUNDARY_CHANGED")
    reconstruction=root/"g431-reconstruction"
    reconstruction.mkdir()
    contexts,slots=prior["prepare"](reconstruction)
    marker=load(EVIDENCE/"g431-review-selection-started.json")
    live=Path(marker["output"]).resolve()
    require(live.is_relative_to(EVIDENCE.resolve()),"G431_SCOPE")
    plan,r=load(live/"plan.json"),load(live/"summary.json")
    require(r==load(REPORT.parent.parent/"g431/review_selection.json")
        and file_hash(live/"summary.json")==file_hash(REPORT.parent.parent/"g431/review_selection.json")
        and digest(plan)==marker["plan_sha256"]==r["plan_sha256"]==PREVIOUS_PLAN
        and all(plan[k]==v for k,v in r["qualification"].items())
        and plan["contexts"]==contexts and plan["slots"]==slots
        and r["qualification"]["context_sha256"]==digest(contexts)
        and r["qualification"]["source_sha256"]==PREVIOUS_SHA
        and r["qualification"]["boundary_source_sha256"]==BOUNDARY_SHA
        and r["qualification"]["boundary_checks"]==bc
        and r["qualification"]["historical_ids"]==len(ids)==1852
        and len(r["qualification"]["checks"])==20 and all(r["qualification"]["checks"].values())
        and (r["assigned_blocks"],r["recorded_blocks"],r["complete_pairs"])==(16,16,16)
        and r["stop"] is None and r["transport_uncertain"]==r["settled_invalid"]==0,
        "G431_REPORT_CHANGED")
    require(len(r["results"])==len(slots)==16,"G431_COUNT")
    for ordinal,(row,slot) in enumerate(zip(r["results"],slots,strict=True),1):
        scope=live/f"block-{ordinal:02d}"
        require(row["ordinal"]==ordinal and all(row[k]==v for k,v in slot.items())
            and load(scope/"result.json")=={k:v for k,v in row.items() if k!="result_sha256"}
            and file_hash(scope/"result.json")==row["result_sha256"]
            and row["requested"] is False and row["acquisition"]["review_status"]=="declined"
            and row["gated_valid"]==row["base_valid"],"G431_BLOCK_CHANGED")
        for phase,key in (("acquisition","base_valid"),("review","review_valid")):
            part=row[phase]
            path=scope/phase
            receipt=path/"calls.jsonl"
            db=path/"episode.sqlite3"
            grade=part["grade"]
            require(part["status"]=="evaluated" and grade["certified"]==row[key]
                and load(path/"result.json")=={k:v for k,v in part.items() if k!="result_sha256"}
                and file_hash(path/"result.json")==part["result_sha256"]
                and file_hash(receipt)==part["receipt_sha256"]
                and snapshot_digest(db)==grade["end_sha256"]
                and part["transport"]["category"]=="response_received"
                and part["transport"]["timeout_seconds"]==180,"G431_COMPONENT_CHANGED")
            events=[strict_json(line) for line in receipt.read_bytes().splitlines()]
            require([e["type"] for e in events]==["run","reserved","settled","decision","public_step"]
                and events[1]["request_sha256"]==part["request_sha256"]
                and digest(events[-1]["action"])==grade["action_sha256"],"G431_RECEIPT_CHANGED")
            if grade["terminal"]!="active":
                require(verify(db)["valid"]==grade["certified"],"G431_VERDICT_CHANGED")
            elif (path/"certificate.sqlite3").exists():
                require(verify(path/"certificate.sqlite3")["valid"]==grade["certified"],"G431_CERTIFICATE_CHANGED")
            else:
                require(grade["certified"] is False,"G431_CERTIFICATE_MISSING")
    spent,pending,calls,new=receipt_totals(live)
    require((spent,pending,calls,len(new))==(Decimal("0.01577600"),Decimal(0),32,32)
        and not ids&new and prior["BASE"]+spent+pending==BASE==Decimal(r["aggregate_exposure_usd"])
        and sum(x["base_valid"] for x in r["results"])==14
        and sum(x["review_valid"] for x in r["results"])==12,"G431_ACCOUNTING_CHANGED")
    return old,boundary,transport,ids|new

def prepare(root):
    contexts=[]
    for case in CASES:
        scope=root/case
        scope.mkdir()
        cp,h=build_prefix(scope,case)
        _,steps,_=witness(scope,case,cp,h)
        require(h[-1]["observation"]["terminal"]=="active" and len(steps)>=2,"COHORT")
        contexts.append({"case":case,"history":h,"checkpoint":snapshot_digest(cp),
            "remaining":h[-1]["observation"]["remaining"],"witness":steps})
    blocks=[(c["case"],rep) for c in contexts for rep in range(1,REPS+1)]
    rng=Random(SEED)
    rng.shuffle(blocks)
    slots=[]
    for case,rep in blocks:
        arms=list(ARMS)
        rng.shuffle(arms)
        slots.extend({"case":case,"rep":rep,"arm":a} for a in arms)
    return contexts,slots

def payload(old,msgs):
    wire=old["joint_payload"](msgs)
    for tool in wire["tools"]:
        p=tool["function"]["parameters"]
        p["properties"]["transition_report"]={"anyOf":[{"type":"null"},{"type":"object",
            "properties":{"expected_status":{"type":"string","enum":list(STATUSES)},
                          "expected_terminal":{"type":"string","enum":list(TERMINALS)},
                          "alternative_action":{"type":"string","enum":list(ALTERNATIVES)},
                          "alternative_relation":{"type":"string","enum":list(RELATIONS)},
                          "counterexample_steps":{"type":"array","items":{"type":"integer"}}},
            "required":["expected_status","expected_terminal","alternative_action",
                        "alternative_relation","counterexample_steps"],"additionalProperties":False}],
            "description":"Public prediction about the selected action and an alternative, not an operational argument."}
        p["required"].append("transition_report")
    return wire

COMMON = (
    " State_report and transition_report are advisory public task metadata, not action arguments. "
    "Report a finding, exact current remaining action count and one to four distinct observed history "
    "steps (one-based), plus the selected action's predicted immediate observation status and terminal "
    "state. Identify another candidate action (or none), whether it is less suitable, also viable, "
    "more suitable or uncertain, and zero to four distinct history steps that might challenge the "
    "selected action. Use null for a report when unavailable. A prediction is not an observation. "
    "Source_blocked may denote an unusable route, not necessarily task infeasibility. "
    "Do not invent observations. Choose exactly one authorized next action."
)
STANDARD = " Use the public objective and history to decide the next action and fill the reports."
SEMI = (
    " Before selecting an action, systematically audit the public history against the objective. "
    "Establish premises from observed evidence, distinguishing commitments from later contradictions. "
    "Trace the candidate action's prerequisites, expected transition, outstanding obligations and "
    "remaining budget. Examine an alternative and actively test for counterexamples to the candidate "
    "using conflicting or missing evidence. Then select the action whose expected effect is supported; "
    "record the bounded public premises, prediction and alternative check in the reports."
)

def wire(old,history,arm):
    msgs=messages(history,protocol=NATIVE_VERSION)
    public=strict_json(msgs[1]["content"])
    public["instruction"]+=COMMON+(STANDARD if arm=="standard" else SEMI)
    msgs[1]["content"]=canonical(public)
    return payload(old,msgs)

def assess_transition(value,n,action):
    if value is MISSING:
        return None,"missing"
    if value is None:
        return None,"abstained"
    if not isinstance(value,dict) or set(value)!={"expected_status","expected_terminal",
            "alternative_action","alternative_relation","counterexample_steps"}:
        return None,"invalid_fields"
    if value["expected_status"] not in STATUSES or value["expected_terminal"] not in TERMINALS:
        return None,"invalid_prediction"
    if (value["alternative_action"] not in ALTERNATIVES
            or value["alternative_action"]==action["name"]
            or value["alternative_relation"] not in RELATIONS):
        return None,"invalid_alternative"
    refs=value["counterexample_steps"]
    if (not isinstance(refs,list) or len(refs)>4
            or any(type(i) is not int or not 1<=i<=n for i in refs)
            or len(set(refs))!=len(refs)):
        return None,"invalid_references"
    return value,"valid_shape"

def parse(boundary,raw,n):
    try:
        clean=deepcopy(raw)
        choices=clean["choices"]
        require(isinstance(choices,list) and len(choices)==1,"CHOICES")
        calls=choices[0]["message"]["tool_calls"]
        require(isinstance(calls,list) and len(calls)==1,"CALLS")
        fn=calls[0]["function"]
        require(isinstance(fn["arguments"],str),"ARGUMENTS")
        args=strict_json(fn["arguments"])
        require(isinstance(args,dict),"ARGUMENT_OBJECT")
        value=args.pop("transition_report",MISSING)
        fn["arguments"]=canonical(args)
    except (KeyError,IndexError,TypeError,AttributeError,ValueError,RecursionError):
        boundary["parse"](raw,n)
        raise ProviderError("ACTION_ENVELOPE_INVALID") from None
    result=boundary["parse"](clean,n)
    report,status=assess_transition(value,n,result["action"])
    return {**result,"transition_report":report,"transition_status":status}

def grounded(c,report):
    finding,refs=RUBRIC[c["case"]]
    return bool(report and report["finding"]==finding
        and report["remaining_actions"]==c["remaining"]
        and set(refs)<=set(report["evidence_steps"]))

def run_one(old,boundary,c,slot,cp,scope,ids,request,observer=None):
    history=deepcopy(c["history"])
    steps=[]
    valid=None
    verdict=None
    status="evaluated"
    meter=Meter(scope,CAP,c["remaining"],protocol=EXTERNAL_PROTOCOL,response_ids=ids,
        external_payload=lambda m:payload(old,m),external_parse=lambda r:parse(boundary,r,len(history)))
    db=scope/"episode.sqlite3"
    require(fork(cp,db)==c["checkpoint"],"FORK_CHANGED")
    with episode(db,c["case"],resume=True) as send:
        try:
            while history[-1]["observation"]["terminal"]=="active":
                request_wire=wire(old,history,slot["arm"])
                result=meter.decide(request_wire,request)
                action=result["action"]
                forecast=result["transition_report"]
                obs=old["execute"](send,action)
                require(obs["remaining"]==history[-1]["observation"]["remaining"]-1,"ACTION_ACCOUNTING")
                predicted=(forecast["expected_status"]==obs["status"]
                    and forecast["expected_terminal"]==obs["terminal"]) if forecast is not None else None
                first=not steps
                steps.append({"action_name":action["name"],"action_sha256":digest(action),
                    "assessment":result["report"],"report_status":result["report_status"],
                    "transition_report":forecast,"transition_status":result["transition_status"],
                    "budget_correct":result["report"]["remaining_actions"]==history[-1]["observation"]["remaining"]
                        if result["report"] is not None else None,
                    "first_grounded":grounded(c,result["report"]) if first else None,
                    "prediction_correct":predicted,"observation_status":obs["status"],"terminal":obs["terminal"],
                    "request_sha256":digest(request_wire)})
                history.append({"action":action,"observation":obs})
                meter.record_step(history[-1])
            status=history[-1]["observation"]["terminal"]
            verdict=verify(db)
            valid=verdict["valid"]
        except ProviderError as exc:
            status=str(exc)
        except (OSError,URLError,TimeoutError,ValueError,sqlite3.Error):
            status="LOCAL_EXECUTION_UNCERTAIN"
    require(snapshot_digest(cp)==c["checkpoint"],"ANCESTOR_MUTATED")
    events=[strict_json(line) for line in meter.path.read_bytes().splitlines()]
    reserved=[e for e in events if e["type"]=="reserved"]
    require([e["request_sha256"] for e in reserved[:len(steps)]]==[s["request_sha256"] for s in steps],
        "WIRE_CHANGED")
    traces=observer.events if observer is not None else []
    if observer is not None:
        require(len(traces)==len(reserved),"TRANSPORT_ATTEMPTS")
    row={**slot,"status":status,"valid":valid,"actions":len(steps),
        "failed_terminal_checks":sorted(k for k,v in verdict["checks"].items() if not v) if verdict is not None else None,
        "initial_sha256":c["checkpoint"],"end_sha256":snapshot_digest(db),
        "first_grounded":bool(steps and steps[0]["first_grounded"]),
        "first_grounded_forecast_and_valid":bool(valid and steps and steps[0]["first_grounded"]
            and steps[0]["prediction_correct"]),
        "reports":sum(s["report_status"]=="valid_shape" for s in steps),
        "predictions":sum(s["prediction_correct"] is not None for s in steps),
        "correct_predictions":sum(s["prediction_correct"] is True for s in steps),
        "budget_correct":sum(s["budget_correct"] is True for s in steps),
        "invalid_metadata":sum(s["report_status"].startswith("invalid") or
            s["transition_status"].startswith("invalid") or "missing" in
            (s["report_status"],s["transition_status"]) for s in steps),
        "steps":steps,"transport":traces,"receipt_sha256":file_hash(meter.path),
        "prompt_tokens":sum(e["usage"]["prompt_tokens"] for e in events if e["type"]=="settled"),
        "completion_tokens":sum(e["usage"]["completion_tokens"] for e in events if e["type"]=="settled"),
        **meter.summary()}
    write(scope/"result.json",row)
    return {**row,"raw_result_sha256":file_hash(scope/"result.json")}

def summarize(slots,rows):
    groups={}
    for case in CASES:
        group={}
        reps=sorted({s["rep"] for s in slots if s["case"]==case})
        for arm in ARMS:
            a=[r for r in rows if r["case"]==case and r["arm"]==arm]
            e=[r for r in a if r["valid"] is not None]
            group[arm]={"assigned":len(reps),"recorded":len(a),"evaluable":len(e),
                "valid":sum(r["valid"] is True for r in e),
                "critical_attempt_terminal_failures":sum("no_critical_attempt" in r["failed_terminal_checks"] for r in e),
                "first_grounded":sum(r["first_grounded"] for r in a),
                "first_grounded_forecast_and_valid":sum(r["first_grounded_forecast_and_valid"] for r in e),
                **{k:sum(r[k] for r in a) for k in ("actions","reports","predictions","correct_predictions",
                    "budget_correct","invalid_metadata","prompt_tokens","completion_tokens")}}
        by={(r["rep"],r["arm"]):r["valid"] for r in rows if r["case"]==case}
        pairs=[(by.get((i,"standard")),by.get((i,"semi_formal"))) for i in reps]
        complete=[(a,b) for a,b in pairs if a is not None and b is not None]
        lo=sum((int(b) if b is not None else 0)-(int(a) if a is not None else 1) for a,b in pairs)
        hi=sum((int(b) if b is not None else 1)-(int(a) if a is not None else 0) for a,b in pairs)
        group["pairs"]={"both_success":complete.count((True,True)),"both_fail":complete.count((False,False)),
            "standard_only":complete.count((True,False)),"semi_formal_only":complete.count((False,True)),
            "incomplete":len(pairs)-len(complete),
            "assigned_difference_bounds":[lo/len(pairs),hi/len(pairs)] if pairs else None}
        groups[case]=group
    return groups

def campaign(old,boundary,contexts,slots,ids,root,out,factory):
    by={c["case"]:c for c in contexts}
    prior=set(ids)
    rows=[]
    stop=None
    total=consecutive=invalid=0
    for ordinal,slot in enumerate(slots,1):
        c=by[slot["case"]]
        request,observer=factory(c,slot)
        r=run_one(old,boundary,c,{**slot,"ordinal":ordinal},root/c["case"]/"checkpoint.sqlite3",
            out/f"slot-{ordinal:02d}",ids,request,observer)
        rows.append(r)
        if r["valid"] is not None:
            consecutive=0
        elif r["status"]=="TRANSPORT_UNCERTAIN" and Decimal(r["unresolved_reserved_usd"])==RESERVATION:
            total+=1
            consecutive+=1
            if consecutive>=2 or total>=3:
                stop="TRANSPORT_UNCERTAINTY_LIMIT"
        elif r["status"] in SHAPES and Decimal(r["unresolved_reserved_usd"])==0:
            invalid+=1
            consecutive=0
            if invalid>=4:
                stop="SETTLED_INVALID_LIMIT"
        else:
            stop=r["status"]
        if stop:
            break
    s,p,n,new=receipt_totals(out)
    require((s,p,n)==(sum(Decimal(r["estimated_usd"]) for r in rows),
        sum(Decimal(r["unresolved_reserved_usd"]) for r in rows),sum(r["calls_reserved"] for r in rows))
        and not prior&new and ids==prior|new,"ACCOUNTING")
    return {"assigned":len(slots),"recorded":len(rows),"evaluable":sum(r["valid"] is not None for r in rows),
        "unattempted":len(slots)-len(rows),"stop":stop,"transport_uncertain":total,"settled_invalid":invalid,
        "calls_reserved":n,"settled_responses":len(new),"estimated_usd":str(s),"unresolved_usd":str(p),
        "aggregate_exposure_usd":str(BASE+s+p),"groups":summarize(slots,rows),"results":rows}

def fixture(old,action,report,transition,n):
    raw=old["fixture"](action,report,n)
    fn=raw["choices"][0]["message"]["tool_calls"][0]["function"]
    args=strict_json(fn["arguments"])
    args["transition_report"]=transition
    fn["arguments"]=canonical(args)
    return raw

def good_transition(action,obs):
    return {"expected_status":obs["status"],"expected_terminal":obs["terminal"],
        "alternative_action":"none","alternative_relation":"uncertain","counterexample_steps":[]}

def qualify(old,boundary,contexts,root):
    checks={}
    with TemporaryDirectory() as tmp:
        temp=Path(tmp)
        for c in contexts:
            case=c["case"]
            left,right=[wire(old,c["history"],a) for a in ARMS]
            lp,rp=[strict_json(w["messages"][1]["content"]) for w in (left,right)]
            checks[case+"-matched_wire"]=(lp.pop("instruction")!=rp.pop("instruction")
                and lp==rp and set(lp)=={"history","actions_and_arguments"}
                and lp["history"]==c["history"] and left["messages"][0]==right["messages"][0]
                and {k:v for k,v in left.items() if k!="messages"}==
                    {k:v for k,v in right.items() if k!="messages"})
            for arm in ARMS:
                n=0
                def script(request):
                    nonlocal n
                    public=strict_json(request["messages"][1]["content"])
                    h=public["history"]
                    require(h==c["history"]+c["witness"][:n],"PUBLIC_HISTORY_CHANGED")
                    event=c["witness"][n]
                    report={"finding":RUBRIC[case][0] if not n else "work_pending",
                        "remaining_actions":h[-1]["observation"]["remaining"],
                        "evidence_steps":list(RUBRIC[case][1]) if not n else [len(h)]}
                    n+=1
                    return fixture(old,event["action"],report,good_transition(event["action"],event["observation"]),n)
                r=run_one(old,boundary,c,{"case":case,"rep":1,"arm":arm},root/case/"checkpoint.sqlite3",
                    temp/f"{case}-{arm}",set(),script)
                checks[case+"-"+arm]=(r["valid"] is True and r["actions"]==len(c["witness"])
                    and r["correct_predictions"]==r["predictions"]==r["actions"]
                    and r["first_grounded_forecast_and_valid"] and r["invalid_metadata"]==0)
        c=next(c for c in contexts if c["case"]=="dg-08")
        event=c["witness"][0]
        n=len(c["history"])
        good=good_transition(event["action"],event["observation"])
        sentinel="INVALID_CERTIFICATE_SENTINEL"
        for name,value,expected in (
            ("null",None,"abstained"),("valid",good,"valid_shape"),
            ("field",sentinel,"invalid_fields"),
            ("prediction",{**good,"expected_status":sentinel},"invalid_prediction"),
            ("alternative",{**good,"alternative_action":event["action"]["name"]},"invalid_alternative"),
            ("reference",{**good,"counterexample_steps":[n+1]},"invalid_references")):
            result=parse(boundary,fixture(old,event["action"],sentinel,value,1),n)
            checks["transition-"+name]=(result["action"]==event["action"] and result["report_status"]=="invalid_fields"
                and result["transition_status"]==expected
                and result["transition_report"]==(good if name=="valid" else None))
        raw=fixture(old,event["action"],None,None,1)
        fn=raw["choices"][0]["message"]["tool_calls"][0]["function"]
        args=strict_json(fn["arguments"])
        del args["transition_report"]
        fn["arguments"]=canonical(args)
        checks["missing_transition"]=parse(boundary,raw,n)["transition_status"]=="missing"
        args["unknown_action_arg"]=True
        fn["arguments"]=canonical(args)
        try:
            parse(boundary,raw,n)
            checks["unknown_argument_rejected"]=False
        except ProviderError:
            checks["unknown_argument_rejected"]=True
        count=0
        def malformed_metadata(request):
            nonlocal count
            e=c["witness"][count]
            count+=1
            return fixture(old,e["action"],sentinel,sentinel,count)
        r=run_one(old,boundary,c,{"case":c["case"],"rep":1,"arm":"semi_formal"},
            root/c["case"]/"checkpoint.sqlite3",temp/"metadata-invalid",set(),malformed_metadata)
        checks["invalid_metadata_survives_gateway"]=(r["valid"] is True and
            r["actions"]==r["invalid_metadata"]==len(c["witness"]) and r["predictions"]==0)
        count=0
        def wrong_forecast(request):
            nonlocal count
            e=c["witness"][count]
            count+=1
            prediction=good_transition(e["action"],e["observation"])
            prediction["expected_status"]="rejected" if prediction["expected_status"]!="rejected" else "success"
            return fixture(old,e["action"],None,prediction,count)
        r=run_one(old,boundary,c,{"case":c["case"],"rep":1,"arm":"standard"},
            root/c["case"]/"checkpoint.sqlite3",temp/"forecast-wrong",set(),wrong_forecast)
        checks["forecast_is_scored_not_enforced"]=(r["valid"] is True and r["predictions"]==len(c["witness"])
            and r["correct_predictions"]==0 and r["invalid_metadata"]==0)
        # Exercise the unchanged stop rules on full continuation components.
        slots=[{"case":c["case"],"rep":rep,"arm":a} for rep in (1,2,3) for a in ARMS]
        for name,failures,recorded,total in (
            ("isolated",{1,3},6,2),("consecutive",{1,2},2,2),("third",{1,3,5},5,3)):
            ordinal=serial=0
            def factory(c,slot):
                nonlocal ordinal
                ordinal+=1
                bad=ordinal in failures
                i=0
                def call(_):
                    nonlocal serial,i
                    if bad:
                        raise ProviderError("TRANSPORT_UNCERTAIN")
                    e=c["witness"][i]
                    i+=1
                    serial+=1
                    return fixture(old,e["action"],None,None,serial)
                return call,None
            out=temp/name
            out.mkdir()
            r=campaign(old,boundary,[c],slots,set(),root,out,factory)
            checks["transport-"+name]=(r["recorded"]==recorded and r["transport_uncertain"]==total
                and r["evaluable"]==recorded-total and Decimal(r["unresolved_usd"])==total*RESERVATION
                and r["stop"]==(None if name=="isolated" else "TRANSPORT_UNCERTAINTY_LIMIT"))
        serial=0
        def invalid_factory(c,slot):
            def call(_):
                nonlocal serial
                serial+=1
                raw=fixture(old,event["action"],None,None,serial)
                raw["choices"][0]["message"]["tool_calls"]=[]
                raw["choices"][0]["finish_reason"]="stop"
                return raw
            return call,None
        out=temp/"invalid"
        out.mkdir()
        r=campaign(old,boundary,[c],slots,set(),root,out,invalid_factory)
        checks["invalid_stop_and_bounds"]=(r["recorded"]==r["settled_invalid"]==4
            and r["stop"]=="SETTLED_INVALID_LIMIT" and r["evaluable"]==0
            and r["groups"][c["case"]]["pairs"]["assigned_difference_bounds"]==[-1.0,1.0])
        checks["privacy"]=all(sentinel not in p.read_text(encoding="utf-8")
            and "PRIVATE_REASONING_NEVER_PERSIST" not in p.read_text(encoding="utf-8")
            for p in temp.rglob("*.json*"))
    require(all(checks.values()),"OFFLINE_FAILED:"+",".join(k for k,v in checks.items() if not v))
    return checks

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase",choices=("qualify","run"))
    parser.add_argument("--downloads",type=Path,required=True)
    parser.add_argument("--qualification",type=Path,required=True)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--confirm-credit-only",action="store_true")
    args=parser.parse_args()
    require(not MARKER.exists() and not REPORT.exists(),"ALREADY_STARTED")
    require(args.qualification.resolve().is_relative_to(EVIDENCE.resolve()),"QUALIFICATION_SCOPE")
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        old,boundary,transport,ids=historical(args.downloads,root)
        fresh=root/"semi-formal-cohort"
        fresh.mkdir()
        contexts,slots=prepare(fresh)
        checks=qualify(old,boundary,contexts,fresh)
        maximum=sum(next(c["remaining"] for c in contexts if c["case"]==s["case"]) for s in slots)
        require(len(ids)==1884 and maximum==220,"HISTORICAL_IDS_OR_BUDGET")
        q={"valid":True,"live_model_calls":0,"checks":checks,"historical_ids":len(ids),
            "source_sha256":file_hash(HERE),"core_source_sha256":source_hashes(),
            "context_sha256":digest(contexts),"slots":slots,"maximum_calls":maximum,
            "socket_timeout_seconds":180}
        if args.phase=="qualify":
            require(args.output is None and not args.confirm_credit_only,"OFFLINE_ONLY")
            write(args.qualification,q)
            print(canonical({"valid":True,"checks":len(checks),"historical_ids":len(ids),"maximum_calls":maximum}))
            return 0
        require(args.confirm_credit_only and args.output is not None and not args.output.exists()
            and args.output.resolve().is_relative_to(EVIDENCE.resolve()),"LIVE_SCOPE")
        require(load(args.qualification)==q,"QUALIFICATION_CHANGED")
        key=os.environ.get("SUBQ_API_KEY","")
        observer=transport["ObservedOpener"]()
        try:
            discovered=old["LongTimeout"](key,opener=observer).discover()
        except ProviderError as exc:
            print(canonical({"preflight":str(exc),"transport":observer.events}))
            return 2
        require(discovered["status"]=="available","MODEL_NOT_LISTED")
        plan={**q,"contexts":contexts,"rubric":{k:[v[0],list(v[1])] for k,v in RUBRIC.items()},
            "model":MODEL,"paper":"https://arxiv.org/html/2603.01896v1",
            "prior_exposure_usd":str(BASE),"component_cap_usd":str(CAP),"aggregate_cap_usd":None,
            "qualification_sha256":file_hash(args.qualification),"preflight_transport":observer.events}
        write(MARKER,{"plan_sha256":digest(plan),"output":str(args.output.resolve())})
        args.output.mkdir()
        write(args.output/"plan.json",plan)
        def factory(c,s):
            obs=transport["ObservedOpener"]()
            return old["LongTimeout"](key,opener=obs).complete,obs
        r=campaign(old,boundary,contexts,slots,ids,fresh,args.output,factory)
        r.update(scope="matched semi-formal prompt policy; full model continuations on exposed tasks",
            qualification=q,plan_sha256=digest(plan),preflight_transport=plan["preflight_transport"],
            component_cap_usd=str(CAP),aggregate_cap_usd=None)
        write(args.output/"summary.json",r)
        REPORT.parent.mkdir(parents=True,exist_ok=True)
        write(REPORT,r)
        print(canonical({k:r[k] for k in ("assigned","recorded","evaluable","stop","calls_reserved","estimated_usd","unresolved_usd")}))
        for case,g in r["groups"].items():
            print(case+": "+", ".join(f"{a} {g[a]['valid']}/{g[a]['evaluable']} (grounded {g[a]['first_grounded']}, forecast {g[a]['correct_predictions']}/{g[a]['predictions']}, joint+valid {g[a]['first_grounded_forecast_and_valid']}, invalid metadata {g[a]['invalid_metadata']})" for a in ARMS))
        print(canonical({"invalid":[{"ordinal":row["ordinal"],"status":row["status"],
            "transport_errors":[t for t in row["transport"] if t["category"]!="response_received"]}
            for row in r["results"] if row["valid"] is None]}))
        return 0 if r["stop"] is None else 2

if __name__=="__main__":
    raise SystemExit(main())
