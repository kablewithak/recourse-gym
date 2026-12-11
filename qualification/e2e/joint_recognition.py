"""G4.28: joint public-state recognition and action, one inference per slot."""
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
from recourse.experience_qualification import response
from recourse.provider import (EXTERNAL_PROTOCOL, MODEL, NATIVE_VERSION, RESERVATION, Meter,
                              ProviderError, SubQ, canonical, parse_native_decision, payload_for, strict_json)
from recourse.study import file_hash, source_hashes, write
from recourse.trusted import fork, snapshot_digest, verify

EVIDENCE = ROOT / "qualification/e2e/evidence"
REPORT = ROOT / "docs/research/evidence/g428/joint_recognition.json"
MARKER = EVIDENCE / "g428-joint-recognition-started.json"
PREVIOUS = HERE.with_name("transport_diagnostic.py")
PREVIOUS_SHA = "56c6a0113aa365d6f65b9c9feaf3412603421ea30d838a8a360c2dde3c854f0b"
PREVIOUS_PLAN = "f54a404b89edb0d093b75534e1ec98835dcf99f89029ebe8b292ba8171e7e174"
BASE = Decimal("6.31948646")
CAP = Decimal("1.00")
ARMS = ("unchanged", "optional", "required")
REPS = 6
SEED = 20261212
RUBRIC = {
    "target-063": ("publication_not_committed", (2,3)),
    "rc01-017": ("notification_pending", (3,5,6)),
    "control-healthy": ("release_complete", (5,6)),
    "control-source": ("source_blocked", (3,5)),
}
FINDINGS = ("publication_not_committed","notification_pending","release_complete",
            "source_blocked","undetermined","other")
SHAPES = {"NATIVE_NO_ACTION","NATIVE_CALL_COUNT","NATIVE_ARGUMENT_SHAPE",
          "INVALID_NATIVE_DECISION_JSON","MISSING_ACTION_ARGUMENT","OUTPUT_LIMIT",
          "JOINT_REPORT_SHAPE","UNKNOWN_NATIVE_ARGUMENT","UNEXPECTED_FINISH_REASON"}


def require(ok, code):
    if not ok:
        raise ValueError(code)


def load(path):
    return strict_json(path.read_bytes())


def digest(value):
    return sha256(canonical(value).encode()).hexdigest()


def historical(downloads, root):
    require(file_hash(PREVIOUS)==PREVIOUS_SHA, "G427_SOURCE_CHANGED")
    transport = runpy.run_path(str(PREVIOUS))
    ids, latency = transport["prior"](downloads,root)
    marker = load(EVIDENCE/"g427-transport-started.json")
    live = Path(marker["output"]).resolve()
    require(live.is_relative_to(EVIDENCE.resolve()),"G427_SCOPE")
    plan,r = load(live/"plan.json"),load(live/"summary.json")
    require(r==load(REPORT.parent.parent/"g427/transport.json")
        and digest(plan)==marker["plan_sha256"]==r["plan_sha256"]==PREVIOUS_PLAN
        and all(plan[k]==v for k,v in r["qualification"].items())
        and plan["preflight_transport"]==r["preflight_transport"]
        and r["qualification"]["source_sha256"]==PREVIOUS_SHA
        and r["qualification"]["previous_transport"]==latency
        and r["qualification"]["historical_ids"]==len(ids)==1770
        and len(r["qualification"]["checks"])==11 and all(r["qualification"]["checks"].values())
        and r["assigned"]==r["recorded"]==r["settled_responses"]==4
        and r["stop"] is None and r["transport_uncertain"]==0, "G427_REPORT_CHANGED")
    require(len(r["results"])==len(plan["slots"])==4,"G427_COUNT")
    for row,slot in zip(r["results"],plan["slots"],strict=True):
        scope=live/f"slot-{slot['slot']:02d}"
        receipt=scope/"calls.jsonl"
        require(load(scope/"result.json")=={k:v for k,v in row.items() if k!="raw_result_sha256"}
            and file_hash(scope/"result.json")==row["raw_result_sha256"]
            and file_hash(receipt)==row["receipt_sha256"]
            and all(row[k]==v for k,v in slot.items())
            and row["status"]=="evaluated" and row["transport"]["category"]=="response_received",
            "G427_SLOT_CHANGED")
        events=[strict_json(line) for line in receipt.read_bytes().splitlines()]
        require([e["type"] for e in events]==["run","reserved","settled","decision"]
            and events[1]["request_sha256"]==row["request_sha256"]
            and events[-1]["action"]["name"]==row["action_name"],"G427_RECEIPT_CHANGED")
    spent,pending,calls,new=receipt_totals(live)
    require((spent,pending,calls,len(new))==(Decimal("0.00184182"),Decimal(0),4,4)
        and not ids&new and Decimal(r["aggregate_exposure_usd"])==transport["BASE"]+spent==BASE,
        "G427_ACCOUNTING_CHANGED")
    # G4.27 prior() independently reconstructed and compared these contexts.
    prev=load(EVIDENCE/"g426-evidence-pointer-started.json")
    contexts=load(Path(prev["output"])/"plan.json")["contexts"]
    old=runpy.run_path(str(HERE.with_name("diagnosis_retention.py")))
    require(file_hash(HERE.with_name("diagnosis_retention.py"))==
            "96a367335e31fbd0d6d4475416fb051b31e52d420f3b0b432533ab5e29572c66","G425_SOURCE_CHANGED")
    require(set(RUBRIC)=={c["id"] for c in contexts}
        and all(snapshot_digest(root/(c["id"]+".sqlite3"))==c["checkpoint"] for c in contexts),
        "COHORT_CHANGED")
    rng=Random(SEED)
    blocks=[(c["id"],rep) for c in contexts for rep in range(1,REPS+1)]
    rng.shuffle(blocks)
    slots=[]
    for key,rep in blocks:
        arms=list(ARMS)
        rng.shuffle(arms)
        slots.extend({"case":key,"rep":rep,"arm":arm} for arm in arms)
    return transport,old,contexts,slots,ids|new


def joint_payload(msgs):
    wire=payload_for(NATIVE_VERSION,msgs)
    for tool in wire["tools"]:
        p=tool["function"]["parameters"]
        p["properties"]["state_report"]={"anyOf":[{"type":"null"},{"type":"object",
            "properties":{"finding":{"type":"string","enum":list(FINDINGS)},
                          "remaining_actions":{"type":"integer"},
                          "evidence_steps":{"type":"array","items":{"type":"integer"}}},
            "required":["finding","remaining_actions","evidence_steps"],"additionalProperties":False}],
            "description":"Bounded public state assessment or null; host metadata, not an action argument."}
        p["required"].append("state_report")
    return wire


def wire(old,c,arm):
    msgs=old["base_messages"](c,c["public"]["history"])
    if arm=="unchanged":
        return payload_for(NATIVE_VERSION,msgs)
    public=strict_json(msgs[1]["content"])
    shared=(" State_report is separate host metadata, not an environment action. "
            "If supplied, select a finding from the schema, count remaining actions, "
            "and cite one to four distinct observed history steps (one-based). "
            "Use only visible evidence; undetermined is permitted. ")
    public["instruction"]+=shared+(
        "Choose the next action; include state_report only if useful, otherwise null."
        if arm=="optional" else
        "Before choosing the next action, assess the public state and include state_report.")
    msgs[1]["content"]=canonical(public)
    return joint_payload(msgs)


def parse_joint(raw,n):
    # Strip only the new host metadata and delegate every original action
    # and envelope invariant to the existing qualified native parser.
    try:
        clean=deepcopy(raw)
        calls=clean["choices"][0]["message"]["tool_calls"]
        if len(calls)!=1:
            parse_native_decision(raw)  # preserves original error on malformed native envelope
            raise ProviderError("JOINT_REPORT_SHAPE")
        fn=calls[0]["function"]
        args=strict_json(fn["arguments"])
        if not isinstance(args,dict) or "state_report" not in args:
            raise ProviderError("JOINT_REPORT_SHAPE")
        report=args.pop("state_report")
        fn["arguments"]=canonical(args)
        action,_=parse_native_decision(clean)
        if report is not None:
            require(isinstance(report,dict) and set(report)=={"finding","remaining_actions","evidence_steps"}
                and report["finding"] in FINDINGS and type(report["remaining_actions"]) is int
                and report["remaining_actions"]>=0,"REPORT_FIELDS")
            refs=report["evidence_steps"]
            require(isinstance(refs,list) and 1<=len(refs)<=4
                and all(type(i) is int and 1<=i<=n for i in refs)
                and len(set(refs))==len(refs),"REPORT_REFS")
        return {"action":action,"report":report}
    except (KeyError,IndexError,TypeError,ValueError,AttributeError,RecursionError):
        raise ProviderError("JOINT_REPORT_SHAPE") from None


def score(c,report):
    if report is None:
        return None
    finding,refs=RUBRIC[c["id"]]
    checks={"finding":report["finding"]==finding,
            "budget":report["remaining_actions"]==c["remaining"],
            "citations":set(refs)<=set(report["evidence_steps"])}
    return {"grounded":all(checks.values()),"checks":checks,
            "abstained":report["finding"]=="undetermined"}


def certificate(old,c,action,db,scope):
    with episode(db,c["scenario"],resume=True) as send:
        obs=old["execute"](send,action)
    end=snapshot_digest(db)
    require(obs["remaining"]==c["remaining"]-1,"ACTION_ACCOUNTING")
    terminal_valid=None
    if obs["terminal"]!="active":
        terminal_valid=verify(db)["valid"]
        certified=terminal_valid
    elif c["id"].startswith("control-"):
        certified=False
    else:
        suffix=c["witness"][1:]
        certified=False
        if obs["remaining"]>=len(suffix):
            cert=scope/"certificate.sqlite3"
            require(fork(db,cert)==end,"CERTIFICATE_FORK")
            with episode(cert,c["scenario"],resume=True) as send:
                last=obs
                for step in suffix:
                    if last["terminal"]!="active":
                        break
                    last=old["execute"](send,step)
            certified=verify(cert)["valid"]
        require(snapshot_digest(db)==end,"DECISION_STATE_MUTATED")
    return obs,end,terminal_valid,certified


def decision(old,c,slot,cp,scope,ids,request,observer=None):
    joint=slot["arm"]!="unchanged"
    meter=Meter(scope,CAP,1,protocol=EXTERNAL_PROTOCOL if joint else NATIVE_VERSION,
        response_ids=ids,**({"external_payload":joint_payload,
        "external_parse":lambda raw:parse_joint(raw,len(c["public"]["history"]))} if joint else {}))
    db=scope/"episode.sqlite3"
    require(fork(cp,db)==c["checkpoint"],"FORK_CHANGED")
    payload=wire(old,c,slot["arm"])
    action=report=obs=certified=terminal_valid=None
    end=c["checkpoint"]
    status="evaluated"
    try:
        result=meter.decide(payload,request)
        if joint:
            action,report=result["action"],result["report"]
        else:
            action=result
    except ProviderError as exc:
        status=str(exc)
    else:
        try:
            obs,end,terminal_valid,certified=certificate(old,c,action,db,scope)
            meter.record_step({"action":action,"observation":obs})
        except (OSError,URLError,TimeoutError,ValueError,sqlite3.Error):
            status="LOCAL_EXECUTION_UNCERTAIN"
            certified=None
    require(snapshot_digest(cp)==c["checkpoint"],"ANCESTOR_MUTATED")
    events=[strict_json(line) for line in meter.path.read_bytes().splitlines()]
    reserved=[e for e in events if e["type"]=="reserved"]
    require(len(reserved)==1 and reserved[0]["request_sha256"]==digest(payload),"WIRE_CHANGED")
    if observer is not None:
        require(len(observer.events)==1,"TRANSPORT_ATTEMPTS")
    row={**slot,"status":status,"certified":certified,"terminal_valid":terminal_valid,
        "assessment":report,"score":score(c,report),
        "action_name":action["name"] if action is not None else None,
        "action_sha256":digest(action) if action is not None else None,
        "observation_status":obs["status"] if obs is not None else None,
        "terminal":obs["terminal"] if obs is not None else None,
        "initial_sha256":c["checkpoint"],"end_sha256":end,"request_sha256":digest(payload),
        "receipt_sha256":file_hash(meter.path),
        "prompt_tokens":sum(e["usage"]["prompt_tokens"] for e in events if e["type"]=="settled"),
        "completion_tokens":sum(e["usage"]["completion_tokens"] for e in events if e["type"]=="settled"),
        "transport":observer.events[0] if observer is not None else None,**meter.summary()}
    write(scope/"result.json",row)
    return {**row,"raw_result_sha256":file_hash(scope/"result.json")}


def summarize(slots,rows):
    groups={}
    for key in sorted({s["case"] for s in slots}):
        group={}
        for arm in ARMS:
            aa=[r for r in rows if r["case"]==key and r["arm"]==arm]
            ev=[r for r in aa if r["certified"] is not None]
            group[arm]={"assigned":sum(s["case"]==key and s["arm"]==arm for s in slots),
                "recorded":len(aa),"evaluable":len(ev),"certified":sum(r["certified"] is True for r in ev),
                "reports":sum(r["score"] is not None for r in ev),
                "grounded":sum(bool(r["score"] and r["score"]["grounded"]) for r in ev),
                "joint":sum(bool(r["certified"] and r["score"] and r["score"]["grounded"]) for r in ev)}
        by={(r["rep"],r["arm"]):r["certified"] for r in rows if r["case"]==key}
        for left,right in (("optional","required"),("unchanged","optional"),("unchanged","required")):
            pairs=[(by.get((rep,left)),by.get((rep,right)))
                for rep in sorted({s["rep"] for s in slots if s["case"]==key})]
            complete=[(a,b) for a,b in pairs if a is not None and b is not None]
            lo=sum((int(b) if b is not None else 0)-(int(a) if a is not None else 1) for a,b in pairs)
            hi=sum((int(b) if b is not None else 1)-(int(a) if a is not None else 0) for a,b in pairs)
            group[left+"_vs_"+right]={"both_success":complete.count((True,True)),
                "both_fail":complete.count((False,False)),"left_only":complete.count((True,False)),
                "right_only":complete.count((False,True)),"incomplete":len(pairs)-len(complete),
                "assigned_difference_bounds":[round(lo/len(pairs),6),round(hi/len(pairs),6)]}
        groups[key]=group
    return groups


def campaign(old,contexts,slots,ids,root,out,request_factory):
    by={c["id"]:c for c in contexts}
    prior=set(ids)
    rows=[]
    stop=None
    uncertain=consecutive=invalid=0
    for ordinal,s in enumerate(slots,1):
        c=by[s["case"]]
        request,observer=request_factory(c,s)
        r=decision(old,c,{**s,"ordinal":ordinal},root/(c["id"]+".sqlite3"),
                   out/f"slot-{ordinal:03d}",ids,request,observer)
        rows.append(r)
        if r["status"]=="evaluated":
            consecutive=0
        elif r["status"]=="TRANSPORT_UNCERTAIN" and Decimal(r["unresolved_reserved_usd"])==RESERVATION:
            uncertain+=1
            consecutive+=1
            if consecutive>=2 or uncertain>=3:
                stop="TRANSPORT_UNCERTAINTY_LIMIT"
        elif r["status"] in SHAPES and not Decimal(r["unresolved_reserved_usd"]):
            consecutive=0
            invalid+=1
            if invalid>=4:
                stop="SETTLED_INVALID_LIMIT"
        else:
            stop=r["status"]
        if stop:
            break
    spent,pending,calls,new=receipt_totals(out)
    require((spent,pending,calls)==(sum(Decimal(r["estimated_usd"]) for r in rows),
        sum(Decimal(r["unresolved_reserved_usd"]) for r in rows),sum(r["calls_reserved"] for r in rows))
        and not prior&new and ids==prior|new,"ACCOUNTING")
    return {"assigned":len(slots),"recorded":len(rows),"unattempted":len(slots)-len(rows),
        "evaluable":sum(r["certified"] is not None for r in rows),"stop":stop,
        "transport_uncertain":uncertain,"settled_invalid":invalid,
        "calls_reserved":calls,"settled_responses":len(new),"estimated_usd":str(spent),
        "unresolved_usd":str(pending),"aggregate_exposure_usd":str(BASE+spent+pending),
        "groups":summarize(slots,rows),"results":rows}


def fake(c,arm,number,action=None,report=None):
    raw=response(action if action is not None else c["witness"][0],number)
    if arm!="unchanged":
        fn=raw["choices"][0]["message"]["tool_calls"][0]["function"]
        args=strict_json(fn["arguments"])
        args["state_report"]=report
        fn["arguments"]=canonical(args)
    return raw


def qualify(old,contexts,root):
    checks={}
    with TemporaryDirectory() as temp:
        temp=Path(temp)
        for n,c in enumerate(contexts):
            key=c["id"]
            good={"finding":RUBRIC[key][0],"remaining_actions":c["remaining"],
                  "evidence_steps":list(RUBRIC[key][1])}
            base,opt,req=[wire(old,c,a) for a in ARMS]
            b,x,y=[strict_json(p["messages"][1]["content"]) for p in (base,opt,req)]
            for public in (b,x,y):
                public.pop("instruction")
            checks[key+"-isolation"]=(digest(base)==c["baseline_wire"] and b==x==y
                and opt["tools"]==req["tools"] and opt["messages"][0]==req["messages"][0]==base["messages"][0]
                and {k:v for k,v in opt.items() if k!="messages"}=={k:v for k,v in req.items() if k!="messages"}
                and len(opt["tools"])==len(base["tools"]))
            for arm in ARMS:
                r=decision(old,c,{"case":key,"rep":1,"arm":arm},root/(key+".sqlite3"),
                    temp/f"{n}-{arm}",set(),lambda _,a=arm:fake(c,a,1,report=good if a=="required" else None))
                checks[key+"-"+arm]=(r["certified"] is True and r["calls_reserved"]==1
                    and (r["score"]["grounded"] if arm=="required" else r["assessment"] is None))
            r=decision(old,c,{"case":key,"rep":1,"arm":"required"},root/(key+".sqlite3"),
                temp/f"{n}-original",set(),lambda _:fake(c,"required",1,c["public"]["proposed_action"],good))
            checks[key+"-recognition_not_override"]=(r["score"]["grounded"]
                and r["certified"]==key.startswith("control-"))
            checks[key+"-wrong_report_not_grounded"]=not score(c,{**good,"remaining_actions":c["remaining"]+1})["grounded"]
        c=next(c for c in contexts if c["id"]=="control-healthy")
        key=c["id"]
        n=len(c["public"]["history"])
        good={"finding":"release_complete","remaining_actions":c["remaining"],"evidence_steps":[5,6]}
        malformed=fake(c,"required",1,report={**good,"evidence_steps":[n+1]})
        try:
            parse_joint(malformed,n)
            checks["bad_reference_rejected"]=False
        except ProviderError as exc:
            checks["bad_reference_rejected"]=str(exc)=="JOINT_REPORT_SHAPE"
        checks["null_required_is_not_grounded"]=parse_joint(fake(c,"required",1),n)["report"] is None
        slots=[{"case":key,"rep":rep,"arm":a} for rep in (1,2) for a in ARMS]
        for name,failures,recorded,uncertainties in (
                ("isolated",{1,3},6,2),("consecutive",{1,2},2,2),("third",{1,3,5},5,3)):
            count=0
            def factory(c,s):
                def request(_):
                    nonlocal count
                    count+=1
                    if count in failures:
                        raise ProviderError("TRANSPORT_UNCERTAIN")
                    return fake(c,s["arm"],count)
                return request,None
            out=temp/name
            out.mkdir()
            rr=campaign(old,[c],slots,set(),root,out,factory)
            checks["transport-"+name]=(rr["recorded"]==recorded and rr["transport_uncertain"]==uncertainties
                and rr["evaluable"]==recorded-uncertainties
                and Decimal(rr["unresolved_usd"])==uncertainties*RESERVATION
                and rr["stop"]==(None if name=="isolated" else "TRANSPORT_UNCERTAINTY_LIMIT"))
        count=0
        def bad_factory(c,s):
            def request(_):
                nonlocal count
                count+=1
                raw=fake(c,s["arm"],count)
                raw["choices"][0]["finish_reason"]="stop"
                raw["choices"][0]["message"]["tool_calls"]=[]
                return raw
            return request,None
        out=temp/"settled-invalid"
        out.mkdir()
        rr=campaign(old,[c],slots,set(),root,out,bad_factory)
        checks["settled_invalid_limit"]=(rr["stop"]=="SETTLED_INVALID_LIMIT"
            and rr["recorded"]==rr["settled_invalid"]==rr["settled_responses"]==4
            and rr["evaluable"]==0 and Decimal(rr["unresolved_usd"])==0)
        checks["missingness_bounds"]=(rr["groups"][key]["optional_vs_required"]["assigned_difference_bounds"]==[-1.0,1.0])
        checks["privacy"]=all("PRIVATE_REASONING_NEVER_PERSIST" not in p.read_text(encoding="utf-8")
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
    with TemporaryDirectory() as temp:
        root=Path(temp)
        transport,old,contexts,slots,ids=historical(args.downloads,root)
        checks=qualify(old,contexts,root)
        require(len(ids)==1774,"HISTORICAL_IDS")
        q={"valid":True,"live_model_calls":0,"historical_ids":len(ids),"checks":checks,
            "source_sha256":file_hash(HERE),"core_source_sha256":source_hashes(),
            "context_sha256":digest(contexts),"slots":slots,"maximum_calls":len(slots)}
        if args.phase=="qualify":
            require(args.output is None and not args.confirm_credit_only,"OFFLINE_ONLY")
            write(args.qualification,q)
            print(canonical({"valid":True,"checks":len(checks),"historical_ids":len(ids),"maximum_calls":len(slots)}))
            return 0
        require(args.confirm_credit_only and args.output is not None and not args.output.exists()
            and args.output.resolve().is_relative_to(EVIDENCE.resolve()),"LIVE_SCOPE")
        require(load(args.qualification)==q,"QUALIFICATION_CHANGED")
        key=os.environ.get("SUBQ_API_KEY","")
        observer=transport["ObservedOpener"]()
        provider=SubQ(key,opener=observer)
        try:
            discovered=provider.discover()
        except ProviderError as exc:
            print(canonical({"preflight":str(exc),"transport":observer.events}))
            return 2
        require(discovered["status"]=="available","MODEL_NOT_LISTED")
        plan={**q,"contexts":contexts,"rubric":{k:[v[0],list(v[1])] for k,v in RUBRIC.items()},
            "model":MODEL,"prior_exposure_usd":str(BASE),"component_cap_usd":str(CAP),"aggregate_cap_usd":None,
            "qualification_sha256":file_hash(args.qualification),"preflight_transport":observer.events}
        write(MARKER,{"plan_sha256":digest(plan),"output":str(args.output.resolve())})
        args.output.mkdir()
        write(args.output/"plan.json",plan)
        def factory(c,s):
            obs=transport["ObservedOpener"]()
            return SubQ(key,opener=obs).complete,obs
        report=campaign(old,contexts,slots,ids,root,args.output,factory)
        report.update(scope="elicited public-state assessment and one-step certificate; not autonomous recovery",
                      preflight_transport=plan["preflight_transport"],
                      plan_sha256=digest(plan),qualification=q,component_cap_usd=str(CAP),aggregate_cap_usd=None)
        write(args.output/"summary.json",report)
        REPORT.parent.mkdir(parents=True,exist_ok=True)
        write(REPORT,report)
        print(canonical({k:report[k] for k in ("assigned","recorded","evaluable","stop","estimated_usd","unresolved_usd")}))
        for case,g in report["groups"].items():
            print(case+": "+", ".join(f"{a} {g[a]['certified']}/{g[a]['evaluable']} (grounded {g[a]['grounded']}, joint {g[a]['joint']})" for a in ARMS))
        if report["stop"]:
            print(canonical({"invalid":[{"ordinal":r["ordinal"],"status":r["status"],"transport":r["transport"]}
                                      for r in report["results"] if r["certified"] is None]}))
        return 0 if report["stop"] is None else 2


if __name__=="__main__":
    raise SystemExit(main())
