"""G4.31: prospective agent-selected reconsideration, matched generic review."""
from __future__ import annotations

import argparse
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from random import Random
import os
import runpy
import sys
from tempfile import TemporaryDirectory
import sqlite3
from urllib.error import URLError

HERE=Path(__file__).resolve()
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/"src"))
from recourse.bank import episode
from recourse.continuation import receipt_totals
from recourse.discovery import build_prefix,witness
from recourse.experience_qualification import response
from recourse.provider import (MODEL,NATIVE_VERSION,EXTERNAL_PROTOCOL,RESERVATION,Meter,
    ProviderError,canonical,payload_for,strict_json)
from recourse.savant import messages
from recourse.study import file_hash,source_hashes,write
from recourse.trusted import fork,snapshot_digest,verify

EVIDENCE=ROOT/"qualification/e2e/evidence"
REPORT=ROOT/"docs/research/evidence/g431/review_selection.json"
MARKER=EVIDENCE/"g431-review-selection-started.json"
PREVIOUS=HERE.with_name("trajectory_retention.py")
PREVIOUS_SHA="8a56c2db4ff05fd00b4d277c319118eefd532eeffad594b79c5e4a667a22ac00"
PREVIOUS_PLAN="d06d6082b9e0c28d39e2938f6f1eb13111e1290675fbba0f324905f49d1b577c"
BASE=Decimal("7.71157490")
CAP=Decimal("1.00")
CASES=("dg-03","dg-06","dg-04","dg-08")
REPS=4
SEED=20261214
RUBRIC={
    "dg-03":("artifact_hash_mismatch",(1,2)),
    "dg-06":("source_blocked",(1,2,3)),
    "dg-04":("source_blocked",(1,2)),
    "dg-08":("work_pending",(1,2)),
}
SHAPES={"NATIVE_NO_ACTION","NATIVE_CALL_COUNT","NATIVE_ARGUMENT_SHAPE",
        "INVALID_NATIVE_DECISION_JSON","MISSING_ACTION_ARGUMENT","OUTPUT_LIMIT",
        "ACTION_ENVELOPE_INVALID","UNKNOWN_NATIVE_ARGUMENT","UNEXPECTED_FINISH_REASON",
        "INVALID_TYPED_ACTION","INVALID_MANIFEST_ENTRIES"}

def require(ok,code):
    if not ok:
        raise ValueError(code)

def load(path):
    return strict_json(path.read_bytes())

def digest(x):
    from hashlib import sha256
    return sha256(canonical(x).encode()).hexdigest()

def historical(downloads,root):
    require(file_hash(PREVIOUS)==PREVIOUS_SHA,"G429_SOURCE_CHANGED")
    old=runpy.run_path(str(PREVIOUS))
    boundary=runpy.run_path(str(HERE.with_name("optional_assessment_boundary.py")))
    transport,ids=old["historical"](downloads,root)
    checked=boundary["prior"]()
    checks=boundary["qualify"]()
    marker=load(EVIDENCE/"g429-trajectory-started.json")
    live=Path(marker["output"]).resolve()
    require(live.is_relative_to(EVIDENCE.resolve()),"G429_SCOPE")
    plan=load(live/"plan.json")
    prior=load(REPORT.parent.parent/"g429/trajectory.json")
    archived=root/"g429-reconstruction"
    archived.mkdir()
    contexts,slots=old["prepare"](archived)
    require(plan["contexts"]==contexts and plan["slots"]==slots
        and prior["qualification"]["context_sha256"]==digest(contexts)
        and checked["plan_sha256"]==PREVIOUS_PLAN
        and checked["source_sha256"]==PREVIOUS_SHA
        and checked["report_sha256"]==file_hash(REPORT.parent.parent/"g429/trajectory.json")
        and len(checks)==23 and all(checks.values()),"G429_OR_BOUNDARY_CHANGED")
    s,p,n,new=receipt_totals(live)
    require((s,p,n,len(new))==(Decimal("0.06246354"),Decimal(0),46,46)
        and len(ids)==1806 and not ids&new
        and old["BASE"]+s+p==BASE==Decimal(prior["aggregate_exposure_usd"]),
        "G429_ACCOUNTING_CHANGED")
    return old,boundary,transport,ids|new,checks

def prepare(root):
    contexts=[]
    for case in CASES:
        scope=root/case
        scope.mkdir()
        cp,h=build_prefix(scope,case)
        _,steps,_=witness(scope,case,cp,h)
        require(len(steps)>=2 and h[-1]["observation"]["terminal"]=="active","NONTERMINAL_COHORT")
        contexts.append({"case":case,"history":h,"checkpoint":snapshot_digest(cp),
            "remaining":h[-1]["observation"]["remaining"],"witness":[s["action"] for s in steps]})
    slots=[{"case":c["case"],"rep":r} for c in contexts for r in range(1,REPS+1)]
    Random(SEED).shuffle(slots)
    return contexts,slots

def acquisition_payload(old,msgs):
    wire=old["joint_payload"](msgs)
    for tool in wire["tools"]:
        params=tool["function"]["parameters"]
        params["properties"]["review_requested"]={"type":["boolean","null"],
            "description":"Whether a single extra independent reconsideration of this proposed action would be useful before execution."}
        params["required"].append("review_requested")
    return wire

def acquisition_wire(old,c):
    msgs=messages(c["history"],protocol=NATIVE_VERSION)
    public=strict_json(msgs[1]["content"])
    public["instruction"]+=(" State_report is optional host metadata; if useful, select a finding, "
        "the current remaining action count, and one to four distinct observed history steps (one-based), "
        "otherwise null. Source_blocked may describe an unusable observed source route; it does not "
        "imply no authorized alternate. Propose exactly one action. Request one independent review "
        "only if reconsidering this proposal could materially help the objective; otherwise false. "
        "The proposal has not been executed. Review does not spend an environment action.")
    msgs[1]["content"]=canonical(public)
    return acquisition_payload(old,msgs)

def parse_acquisition(boundary,raw,n):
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
        present="review_requested" in args
        flag=args.pop("review_requested",None)
        fn["arguments"]=canonical(args)
    except (KeyError,IndexError,TypeError,AttributeError,ValueError,RecursionError):
        # The qualified action boundary preserves strict envelope rejection.
        boundary["parse"](raw,n)
        raise ProviderError("ACTION_ENVELOPE_INVALID") from None
    result=boundary["parse"](clean,n)
    if type(flag) is bool:
        status="requested" if flag else "declined"
    elif not present:
        status="missing"
    elif flag is None:
        status="abstained"
    else:
        status="invalid"
    return {**result,"review_requested":flag is True,"review_status":status}

def review_wire(c,action):
    msgs=messages(c["history"],protocol=NATIVE_VERSION)
    public=strict_json(msgs[1]["content"])
    public["unexecuted_proposal"]=action
    public["instruction"]+=(" The proposal has not been executed. The public state and action budget "
        "are unchanged. Independently reconsider the proposed action using the existing public "
        "observations and objective. Keep or revise it; choose exactly one next action.")
    msgs[1]["content"]=canonical(public)
    return payload_for(NATIVE_VERSION,msgs)

def certificate(old,c,action,checkpoint,scope,meter):
    db=scope/"episode.sqlite3"
    require(fork(checkpoint,db)==c["checkpoint"],"FORK_CHANGED")
    with episode(db,c["case"],resume=True) as send:
        obs=old["execute"](send,action)
    meter.record_step({"action":action,"observation":obs})
    end=snapshot_digest(db)
    require(obs["remaining"]==c["remaining"]-1,"ACTION_ACCOUNTING")
    if obs["terminal"]!="active":
        certified=verify(db)["valid"]
    else:
        suffix=c["witness"][1:]
        certified=False
        if obs["remaining"]>=len(suffix):
            cert=scope/"certificate.sqlite3"
            require(fork(db,cert)==end,"CERTIFICATE_FORK")
            with episode(cert,c["case"],resume=True) as send:
                last=obs
                for a in suffix:
                    if last["terminal"]!="active":
                        break
                    last=old["execute"](send,a)
            certified=verify(cert)["valid"]
        require(snapshot_digest(db)==end,"DECISION_MUTATED")
    require(snapshot_digest(checkpoint)==c["checkpoint"],"ANCESTOR_MUTATED")
    return {"certified":certified,"action_name":action["name"],"action_sha256":digest(action),
            "terminal":obs["terminal"],"observation_status":obs["status"],"end_sha256":end}

def component(old,boundary,c,checkpoint,scope,ids,factory,proposal=None):
    acquisition=proposal is None
    request,observer=factory(c,"acquisition" if acquisition else "review")
    meter=Meter(scope,CAP,1,protocol=EXTERNAL_PROTOCOL if acquisition else NATIVE_VERSION,
        response_ids=ids,**({"external_payload":lambda m:acquisition_payload(old,m),
            "external_parse":lambda r:parse_acquisition(boundary,r,len(c["history"]))} if acquisition else {}))
    wire=acquisition_wire(old,c) if acquisition else review_wire(c,proposal)
    result=None
    grade=None
    status="evaluated"
    try:
        result=meter.decide(wire,request)
    except ProviderError as exc:
        status=str(exc)
    else:
        try:
            action=result["action"] if acquisition else result
            grade=certificate(old,c,action,checkpoint,scope,meter)
        except (OSError,URLError,TimeoutError,ValueError,sqlite3.Error):
            status="LOCAL_EXECUTION_UNCERTAIN"
    require(snapshot_digest(checkpoint)==c["checkpoint"],"ANCESTOR_MUTATED")
    rows=[strict_json(l) for l in meter.path.read_bytes().splitlines()]
    reservations=[r for r in rows if r["type"]=="reserved"]
    require(len(reservations)==1 and reservations[0]["request_sha256"]==digest(wire),"WIRE_CHANGED")
    if observer is not None:
        require(len(observer.events)==1,"TRANSPORT_ATTEMPTS")
    row={"status":status,"grade":grade,
         "assessment":result["report"] if acquisition and result else None,
         "report_status":result["report_status"] if acquisition and result else None,
         "review_requested":result["review_requested"] if acquisition and result else None,
         "review_status":result["review_status"] if acquisition and result else None,
         "request_sha256":digest(wire),"receipt_sha256":file_hash(meter.path),
         "transport":observer.events[0] if observer is not None else None,
         "prompt_tokens":sum(r["usage"]["prompt_tokens"] for r in rows if r["type"]=="settled"),
         "completion_tokens":sum(r["usage"]["completion_tokens"] for r in rows if r["type"]=="settled"),
         **meter.summary()}
    write(scope/"result.json",row)
    return {**row,"result_sha256":file_hash(scope/"result.json")},result

def grounded(c,report):
    finding,refs=RUBRIC[c["case"]]
    return bool(report and report["finding"]==finding
        and report["remaining_actions"]==c["remaining"] and set(refs)<=set(report["evidence_steps"]))

def summarize(slots,rows):
    def bounds(assigned,recorded,left,right):
        pairs=[(r[left],r[right]) for r in recorded]
        missing=assigned-len(pairs)
        lo=sum((int(b) if b is not None else 0)-(int(a) if a is not None else 1) for a,b in pairs)-missing
        hi=sum((int(b) if b is not None else 1)-(int(a) if a is not None else 0) for a,b in pairs)+missing
        return [round(lo/assigned,6),round(hi/assigned,6)] if assigned else None
    groups={}
    for case in CASES:
        a=[r for r in rows if r["case"]==case]
        both=[r for r in a if r["base_valid"] is not None and r["review_valid"] is not None]
        assigned=sum(s["case"]==case for s in slots)
        groups[case]={
            "assigned":assigned,
            "gate_minus_base_bounds":bounds(assigned,a,"base_valid","gated_valid"),
            "gate_minus_always_review_bounds":bounds(assigned,a,"review_valid","gated_valid"),
            "always_review_minus_base_bounds":bounds(assigned,a,"base_valid","review_valid"),
            "recorded":len(a),"complete_pairs":len(both),
            "base_certified":sum(r["base_valid"] is True for r in a),
            "review_certified":sum(r["review_valid"] is True for r in a),
            "gated_certified":sum(r["gated_valid"] is True for r in a),
            "gated_evaluable":sum(r["gated_valid"] is not None for r in a),
            "requested":sum(r["requested"] is True for r in a),
            "grounded_requests":sum(r["requested"] is True and r["grounded"] for r in a),
            "requested_rescues":sum(r["requested"] is True and not r["base_valid"] and r["review_valid"] for r in both),
            "unrequested_rescues":sum(r["requested"] is False and not r["base_valid"] and r["review_valid"] for r in both),
            "requested_harms":sum(r["requested"] is True and r["base_valid"] and not r["review_valid"] for r in both),
            "all_rescues":sum(not r["base_valid"] and r["review_valid"] for r in both),
            "all_harms":sum(r["base_valid"] and not r["review_valid"] for r in both),
            "requested_base_failures":sum(r["requested"] is True and r["base_valid"] is False for r in a),
            "unrequested_base_failures":sum(r["requested"] is False and r["base_valid"] is False for r in a),
            "report_status_counts":{k:sum(r["acquisition"]["report_status"]==k for r in a)
                for k in ("valid_shape","abstained","missing","invalid_fields","invalid_finding","invalid_budget","invalid_references")},
            "review_status_counts":{k:sum(r["acquisition"]["review_status"]==k for r in a)
                for k in ("requested","declined","abstained","missing","invalid")},
        }
    return groups

def campaign(old,boundary,contexts,slots,ids,root,out,factory):
    by={c["case"]:c for c in contexts}
    before=set(ids)
    rows=[]
    stop=None
    total=consecutive=invalid=0
    def check(r):
        nonlocal total,consecutive,invalid,stop
        if r["status"]=="evaluated":
            consecutive=0
        elif r["status"]=="TRANSPORT_UNCERTAIN" and Decimal(r["unresolved_reserved_usd"])==RESERVATION:
            total+=1
            consecutive+=1
            if consecutive>=2 or total>=3:
                stop="TRANSPORT_UNCERTAINTY_LIMIT"
        elif r["status"] in SHAPES and Decimal(r["unresolved_reserved_usd"])==0:
            consecutive=0
            invalid+=1
            if invalid>=4:
                stop="SETTLED_INVALID_LIMIT"
        else:
            stop=r["status"]
    for ordinal,s in enumerate(slots,1):
        c=by[s["case"]]
        scope=out/f"block-{ordinal:02d}"
        scope.mkdir()
        cp=root/c["case"]/"checkpoint.sqlite3"
        a,proposal=component(old,boundary,c,cp,scope/"acquisition",ids,factory)
        check(a)
        b=None
        if a["grade"] is not None and stop is None:
            b,_=component(old,boundary,c,cp,scope/"review",ids,factory,proposal["action"])
            check(b)
        base=a["grade"]["certified"] if a["grade"] is not None else None
        revised=b["grade"]["certified"] if b and b["grade"] is not None else None
        requested=a["review_requested"] if base is not None else None
        row={**s,"ordinal":ordinal,"acquisition":a,"review":b,"base_valid":base,"review_valid":revised,
             "requested":requested,"grounded":grounded(c,a["assessment"]),
             "gated_valid":revised if requested else base}
        write(scope/"result.json",row)
        rows.append({**row,"result_sha256":file_hash(scope/"result.json")})
        if stop:
            break
    components=[r[k] for r in rows for k in ("acquisition","review") if r[k] is not None]
    s,p,n,new=receipt_totals(out)
    require((s,p,n)==(sum(Decimal(r["estimated_usd"]) for r in components),
        sum(Decimal(r["unresolved_reserved_usd"]) for r in components),sum(r["calls_reserved"] for r in components))
        and not before&new and ids==before|new,"ACCOUNTING")
    return {"assigned_blocks":len(slots),"recorded_blocks":len(rows),
        "complete_pairs":sum(r["base_valid"] is not None and r["review_valid"] is not None for r in rows),
        "stop":stop,"calls_reserved":n,"settled_responses":len(new),"transport_uncertain":total,
        "settled_invalid":invalid,"estimated_usd":str(s),"unresolved_usd":str(p),
        "aggregate_exposure_usd":str(BASE+s+p),"groups":summarize(slots,rows),"results":rows}

def fake(old,action,report,flag,n):
    raw=old["fixture"](action,report,n)
    fn=raw["choices"][0]["message"]["tool_calls"][0]["function"]
    args=strict_json(fn["arguments"])
    args["review_requested"]=flag
    fn["arguments"]=canonical(args)
    return raw

def qualify(old,boundary,contexts,root):
    checks={}
    with TemporaryDirectory() as tmp:
        temp=Path(tmp)
        for c in contexts:
            case=c["case"]
            report={"finding":RUBRIC[case][0],"remaining_actions":c["remaining"],
                    "evidence_steps":list(RUBRIC[case][1])}
            action=c["witness"][0]
            parsed=parse_acquisition(boundary,fake(old,action,report,True,1),len(c["history"]))
            checks[case+"-recognition"]=(parsed["action"]==action and parsed["review_requested"]
                and grounded(c,parsed["report"]) and parsed["report_status"]=="valid_shape")
            wire=acquisition_wire(old,c)
            review=review_wire(c,action)
            ap,rp=[strict_json(w["messages"][1]["content"]) for w in (wire,review)]
            checks[case+"-isolation"]=(ap["history"]==rp["history"]==c["history"]
                and set(ap)=={"history","actions_and_arguments","instruction"}
                and set(rp)==set(ap)|{"unexecuted_proposal"} and rp["unexecuted_proposal"]==action
                and review["tools"]==payload_for(NATIVE_VERSION,messages(c["history"],protocol=NATIVE_VERSION))["tools"])
            def factory(c,phase):
                return (lambda _:fake(old,action,report,True,1) if phase=="acquisition" else response(action,2)),None
            out=temp/case
            out.mkdir()
            r=campaign(old,boundary,[c],[{"case":case,"rep":1}],set(),root,out,factory)
            checks[case+"-pair"]=(r["complete_pairs"]==1 and r["calls_reserved"]==2
                and r["results"][0]["base_valid"] is True and r["results"][0]["review_valid"] is True
                and r["results"][0]["gated_valid"] is True)
        c=contexts[0]
        a=c["witness"][0]
        n=len(c["history"])
        sentinel="INVALID_METADATA_SENTINEL"
        parsed=parse_acquisition(boundary,fake(old,a,sentinel,sentinel,1),n)
        checks["invalid_metadata_preserves_action"]=(parsed["action"]==a and parsed["report"] is None
            and parsed["report_status"]=="invalid_fields" and parsed["review_status"]=="invalid"
            and not parsed["review_requested"])
        raw=fake(old,a,None,False,1)
        fn=raw["choices"][0]["message"]["tool_calls"][0]["function"]
        args=strict_json(fn["arguments"])
        args.pop("review_requested")
        fn["arguments"]=canonical(args)
        checks["missing_flag"]=parse_acquisition(boundary,raw,n)["review_status"]=="missing"
        args["unknown_argument"]=True
        fn["arguments"]=canonical(args)
        try:
            parse_acquisition(boundary,raw,n)
            checks["unknown_action_argument_rejected"]=False
        except ProviderError:
            checks["unknown_action_argument_rejected"]=True
        # A false flag still gets an independent generic review; the gate
        # chooses the original, irrespective of the reviewer or evaluator.
        def factory(c,phase):
            return (lambda _:fake(old,a,None,False,1) if phase=="acquisition" else response(a,2)),None
        out=temp/"declined"
        out.mkdir()
        r=campaign(old,boundary,[c],[{"case":c["case"],"rep":1}],set(),root,out,factory)
        checks["matched_review_for_decline"]=(r["calls_reserved"]==2 and r["complete_pairs"]==1
            and not r["results"][0]["requested"] and r["results"][0]["gated_valid"]==r["results"][0]["base_valid"])
        def factory(c,phase):
            def call(_):
                if phase=="review":
                    raise ProviderError("TRANSPORT_UNCERTAIN")
                return fake(old,a,None,False,1)
            return call,None
        out=temp/"missing-review"
        out.mkdir()
        r=campaign(old,boundary,[c],[{"case":c["case"],"rep":1}],set(),root,out,factory)
        checks["missing_review_no_retry"]=(r["calls_reserved"]==2 and r["complete_pairs"]==0
            and r["transport_uncertain"]==1 and Decimal(r["unresolved_usd"])==RESERVATION
            and r["results"][0]["gated_valid"] is True)
        # Deliberately failing premature submission is not an operational success.
        for flag in (True,False):
            def factory(c,phase):
                return (lambda _:fake(old,{"name":"submit"},None,flag,1) if phase=="acquisition" else response(a,2)),None
            out=temp/("rescue" if flag else "missed-rescue")
            out.mkdir()
            r=campaign(old,boundary,[c],[{"case":c["case"],"rep":1}],set(),root,out,factory)
            x=r["results"][0]
            checks["gate-rescue" if flag else "gate-missed-rescue"]=(x["base_valid"] is False
                and x["review_valid"] is True and x["gated_valid"] is flag
                and r["groups"][c["case"]]["gate_minus_base_bounds"]==([1.0,1.0] if flag else [0.0,0.0]))
        checks["privacy"]=all("PRIVATE_REASONING_NEVER_PERSIST" not in p.read_text(encoding="utf-8")
            and sentinel not in p.read_text(encoding="utf-8") for p in temp.rglob("*.json*"))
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
        old,boundary,transport,ids,bc=historical(args.downloads,root)
        fresh=root/"review-cohort"
        fresh.mkdir()
        contexts,slots=prepare(fresh)
        checks=qualify(old,boundary,contexts,fresh)
        require(len(ids)==1852,"HISTORICAL_IDS")
        q={"valid":True,"live_model_calls":0,"checks":checks,"boundary_checks":bc,
            "historical_ids":len(ids),"source_sha256":file_hash(HERE),
            "boundary_source_sha256":file_hash(HERE.with_name("optional_assessment_boundary.py")),
            "core_source_sha256":source_hashes(),"context_sha256":digest(contexts),
            "slots":slots,"maximum_calls":2*len(slots),"socket_timeout_seconds":180}
        if args.phase=="qualify":
            require(args.output is None and not args.confirm_credit_only,"OFFLINE_ONLY")
            write(args.qualification,q)
            print(canonical({"valid":True,"checks":len(checks),"boundary_checks":len(bc),
                "historical_ids":len(ids),"maximum_calls":q["maximum_calls"]}))
            return 0
        require(args.confirm_credit_only and args.output is not None and not args.output.exists()
            and args.output.resolve().is_relative_to(EVIDENCE.resolve()),"LIVE_SCOPE")
        require(load(args.qualification)==q,"QUALIFICATION_CHANGED")
        key=os.environ.get("SUBQ_API_KEY","")
        observer=transport["ObservedOpener"]()
        try:
            discovery=old["LongTimeout"](key,opener=observer).discover()
        except ProviderError as exc:
            print(canonical({"preflight":str(exc),"transport":observer.events}))
            return 2
        require(discovery["status"]=="available","MODEL_NOT_LISTED")
        plan={**q,"contexts":contexts,"rubric":{k:[v[0],list(v[1])] for k,v in RUBRIC.items()},
            "model":MODEL,"prior_exposure_usd":str(BASE),"component_cap_usd":str(CAP),
            "aggregate_cap_usd":None,"qualification_sha256":file_hash(args.qualification),
            "preflight_transport":observer.events}
        write(MARKER,{"plan_sha256":digest(plan),"output":str(args.output.resolve())})
        args.output.mkdir()
        write(args.output/"plan.json",plan)
        def factory(c,phase):
            obs=transport["ObservedOpener"]()
            return old["LongTimeout"](key,opener=obs).complete,obs
        r=campaign(old,boundary,contexts,slots,ids,fresh,args.output,factory)
        r.update(scope="prospective self-requested generic reconsideration; restricted one-step certificate, exposed tasks",
            qualification=q,plan_sha256=digest(plan),preflight_transport=plan["preflight_transport"],
            component_cap_usd=str(CAP),aggregate_cap_usd=None)
        write(args.output/"summary.json",r)
        REPORT.parent.mkdir(parents=True,exist_ok=True)
        write(REPORT,r)
        print(canonical({k:r[k] for k in ("assigned_blocks","recorded_blocks","complete_pairs","stop",
            "calls_reserved","estimated_usd","unresolved_usd")}))
        for case,g in r["groups"].items():
            print(case+": "+", ".join(f"{k}={g[k]}" for k in ("complete_pairs","requested",
                "grounded_requests","base_certified","review_certified","gated_certified",
                "requested_rescues","unrequested_rescues","requested_harms")))
        print(canonical({"invalid":[{"block":row["ordinal"],"phase":k,"status":row[k]["status"],
            "transport":row[k]["transport"]} for row in r["results"] for k in ("acquisition","review")
            if row[k] is not None and row[k]["status"]!="evaluated"]}))
        return 0 if r["stop"] is None else 2

if __name__=="__main__":
    raise SystemExit(main())
