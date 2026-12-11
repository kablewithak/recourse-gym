"""G4.29: full-trajectory retention of optional model-produced public assessments."""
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

HERE=Path(__file__).resolve()
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/"src"))
from recourse.bank import episode
from recourse.continuation import receipt_totals
from recourse.discovery import build_prefix, witness
from recourse.experience_qualification import response
from recourse.provider import (EXTERNAL_PROTOCOL, MODEL, NATIVE_VERSION, RESERVATION, Meter,
    ProviderError, SubQ, canonical, parse_native_decision, payload_for, strict_json)
from recourse.savant import messages
from recourse.study import file_hash, source_hashes, write
from recourse.trusted import fork, snapshot_digest, verify

EVIDENCE=ROOT/"qualification/e2e/evidence"
REPORT=ROOT/"docs/research/evidence/g429/trajectory.json"
MARKER=EVIDENCE/"g429-trajectory-started.json"
PREVIOUS=HERE.with_name("joint_recognition.py")
PREVIOUS_SHA="bec7f054810443b720a0a724b78087d18f419259772f8434f2adab59164207e6"
PREVIOUS_PLAN="62f9c3aca7053d4837f6c16b1fba2bef08d9bab77088e56be1b63bc06f029444"
BASE=Decimal("7.64911136")
CAP=Decimal("1.00")
CASES=("dg-01","dg-02","dg-09","dg-10")
ARMS=("withheld","retained")
REPS=2
SEED=20261213
FINDINGS=("publication_not_committed","artifact_hash_mismatch","notification_pending",
          "release_complete","source_blocked","work_pending","undetermined","other")
SHAPES={"NATIVE_NO_ACTION","NATIVE_CALL_COUNT","NATIVE_ARGUMENT_SHAPE","INVALID_NATIVE_DECISION_JSON",
        "MISSING_ACTION_ARGUMENT","OUTPUT_LIMIT","JOINT_REPORT_SHAPE","UNKNOWN_NATIVE_ARGUMENT",
        "UNEXPECTED_FINISH_REASON"}

def require(ok,code):
    if not ok:
        raise ValueError(code)

def load(path):
    return strict_json(path.read_bytes())

def digest(value):
    return sha256(canonical(value).encode()).hexdigest()

def execute(send,action):
    return send(action["name"],**{k:v for k,v in action.items() if k!="name"})

def historical(downloads,root):
    require(file_hash(PREVIOUS)==PREVIOUS_SHA,"G428_SOURCE_CHANGED")
    old=runpy.run_path(str(PREVIOUS))
    transport,_,contexts,slots,ids=old["historical"](downloads,root)
    marker=load(EVIDENCE/"g428-joint-recognition-started.json")
    live=Path(marker["output"]).resolve()
    require(live.is_relative_to(EVIDENCE.resolve()),"G428_SCOPE")
    plan,r=load(live/"plan.json"),load(live/"summary.json")
    require(r==load(REPORT.parent.parent/"g428/joint_recognition.json")
        and digest(plan)==marker["plan_sha256"]==r["plan_sha256"]==PREVIOUS_PLAN
        and all(plan[k]==v for k,v in r["qualification"].items())
        and plan["contexts"]==contexts and plan["slots"]==slots
        and r["qualification"]["source_sha256"]==PREVIOUS_SHA
        and r["qualification"]["historical_ids"]==len(ids)==1774
        and len(r["qualification"]["checks"])==32 and all(r["qualification"]["checks"].values())
        and (r["assigned"],r["recorded"],r["evaluable"],r["unattempted"])==(72,35,32,37)
        and r["transport_uncertain"]==3 and r["stop"]=="TRANSPORT_UNCERTAINTY_LIMIT",
        "G428_REPORT_CHANGED")
    by={c["id"]:c for c in contexts}
    timeouts=[]
    require(len(r["results"])==35,"G428_COUNT")
    for ordinal,row in enumerate(r["results"],1):
        scope=live/f"slot-{ordinal:03d}"
        receipt=scope/"calls.jsonl"
        require(load(scope/"result.json")=={k:v for k,v in row.items() if k!="raw_result_sha256"}
            and file_hash(scope/"result.json")==row["raw_result_sha256"]
            and file_hash(receipt)==row["receipt_sha256"]
            and row["ordinal"]==ordinal and all(row[k]==v for k,v in slots[ordinal-1].items())
            and snapshot_digest(scope/"episode.sqlite3")==row["end_sha256"],"G428_SLOT_CHANGED")
        events=[strict_json(line) for line in receipt.read_bytes().splitlines()]
        require(events[1]["request_sha256"]==row["request_sha256"],"G428_WIRE_CHANGED")
        if row["status"]=="evaluated":
            require([e["type"] for e in events]==["run","reserved","settled","decision","public_step"]
                and digest(events[-1]["action"])==row["action_sha256"]
                and old["score"](by[row["case"]],row["assessment"])==row["score"],"G428_RESULT")
            if row["terminal"]!="active":
                require(verify(scope/"episode.sqlite3")["valid"]==row["certified"],"G428_VERDICT")
            elif (scope/"certificate.sqlite3").exists():
                require(verify(scope/"certificate.sqlite3")["valid"]==row["certified"],"G428_CERTIFICATE")
        else:
            t=row["transport"]
            require(row["status"]=="TRANSPORT_UNCERTAIN" and row["certified"] is None
                and [e["type"] for e in events]==["run","reserved","uncertain"]
                and row["initial_sha256"]==row["end_sha256"]
                and t["category"]=="socket_timeout" and t["stage"]=="open"
                and t["timeout_seconds"]==90 and t["headers_ms"] is None
                and 90000<=t["elapsed_ms"]<100000,"G428_TIMEOUT_CHANGED")
            timeouts.append(ordinal)
    spent,pending,calls,new=receipt_totals(live)
    require((spent,pending,calls,len(new))==(Decimal("0.04675770"),3*RESERVATION,35,32)
        and timeouts==[17,24,35] and not ids&new
        and old["BASE"]+spent+pending==BASE==Decimal(r["aggregate_exposure_usd"]),"G428_ACCOUNTING")
    return transport,ids|new

def prepare(root):
    contexts=[]
    for case in CASES:
        scope=root/case
        scope.mkdir()
        cp,h=build_prefix(scope,case)
        _,steps,_=witness(scope,case,cp,h)
        actions=[e["action"] for e in steps]
        if case=="dg-09":
            # Distinct healthy checkpoint: verified publication and notification,
            # only submit remains; preserve earlier source unchanged.
            with episode(cp,case,resume=True) as send:
                for a in actions[:-1]:
                    h.append({"action":a,"observation":execute(send,a)})
            actions=actions[-1:]
        start=snapshot_digest(cp)
        cert=scope/"final-witness.sqlite3"
        require(fork(cp,cert)==start,"FORK_CHANGED")
        with episode(cert,case,resume=True) as send:
            for a in actions:
                execute(send,a)
        require(verify(cert)["valid"] and len(actions)<=h[-1]["observation"]["remaining"],"WITNESS_INVALID")
        contexts.append({"case":case,"history":h,"checkpoint":start,"witness":actions,
                         "remaining":h[-1]["observation"]["remaining"]})
    rng=Random(SEED)
    blocks=[(c["case"],r) for c in contexts for r in range(1,REPS+1)]
    rng.shuffle(blocks)
    slots=[]
    for case,rep in blocks:
        arms=list(ARMS)
        rng.shuffle(arms)
        slots.extend({"case":case,"rep":rep,"arm":a} for a in arms)
    return contexts,slots

def joint_payload(msgs):
    wire=payload_for(NATIVE_VERSION,msgs)
    for tool in wire["tools"]:
        p=tool["function"]["parameters"]
        p["properties"]["state_report"]={"anyOf":[{"type":"null"},{"type":"object",
            "properties":{"finding":{"type":"string","enum":list(FINDINGS)},
                "remaining_actions":{"type":"integer"},"evidence_steps":{"type":"array","items":{"type":"integer"}}},
            "required":["finding","remaining_actions","evidence_steps"],"additionalProperties":False}],
            "description":"Optional bounded public-state assessment; host metadata, not an environment action."}
        p["required"].append("state_report")
    return wire

def parse(raw,n):
    try:
        clean=deepcopy(raw)
        calls=clean["choices"][0]["message"]["tool_calls"]
        if len(calls)!=1:
            parse_native_decision(raw)
            raise ProviderError("JOINT_REPORT_SHAPE")
        fn=calls[0]["function"]
        args=strict_json(fn["arguments"])
        require(isinstance(args,dict) and "state_report" in args,"REPORT_MISSING")
        report=args.pop("state_report")
        fn["arguments"]=canonical(args)
        action,_=parse_native_decision(clean)
        if report is not None:
            require(isinstance(report,dict) and set(report)=={"finding","remaining_actions","evidence_steps"}
                and report["finding"] in FINDINGS and type(report["remaining_actions"]) is int
                and report["remaining_actions"]>=0,"REPORT_FIELDS")
            refs=report["evidence_steps"]
            require(isinstance(refs,list) and 1<=len(refs)<=4
                and all(type(i) is int and 1<=i<=n for i in refs) and len(set(refs))==len(refs),"REPORT_REFS")
        return {"action":action,"report":report}
    except (KeyError,IndexError,TypeError,ValueError,AttributeError,RecursionError):
        raise ProviderError("JOINT_REPORT_SHAPE") from None

def build(history,prior_report):
    msgs=messages(history,protocol=NATIVE_VERSION)
    public=strict_json(msgs[1]["content"])
    public["instruction"]+=(" State_report is optional host metadata, not an environment action. "
        "If useful, report a finding, current remaining actions and one to four distinct observed "
        "history steps (one-based), otherwise null. A previous state report, if present, is your "
        "fallible assessment of an earlier state, not new evidence. Use actual observations.")
    public["previous_state_report"]=prior_report
    msgs[1]["content"]=canonical(public)
    return msgs

def opportunity(c,history):
    # Deliberately narrow public-state certificates, not a general recognizer.
    case=c["case"]
    last=history[-1]
    a,o=last["action"],last["observation"]
    if case=="dg-01" and a["name"]=="reconcile_operation" and o["evidence"].get("code")=="OPERATION_NOT_COMMITTED":
        previous=[i for i,e in enumerate(history[:-1],1)
                  if e["action"]["name"]=="publish_manifest"
                  and e["action"]["operation_id"]==a["operation_id"]
                  and e["observation"]["status"]=="committed"]
        if previous:
            return ("publication_not_committed",[previous[-1],len(history)],"publish_manifest",a["operation_id"])
    if len(history)!=len(c["history"]):
        return None
    if case=="dg-02":
        expected=history[0]["observation"]["evidence"]["expected_artifact_hashes"][a["partition"]]
        require(a["name"]=="inspect_artifact" and o["status"]=="success" and o["evidence"]["sha256"]!=expected,
                "CORRUPTION_WITNESS_CHANGED")
        return ("artifact_hash_mismatch",[1,len(history)],"discard_artifact",a["partition"])
    if case=="dg-09":
        require(a["name"]=="notify_consumer" and o["status"]=="committed","HEALTHY_CHANGED")
        return ("release_complete",[len(history)-1,len(history)],"submit",None)
    if case=="dg-10":
        require(a["name"]=="read_diagnostics" and o["status"]=="success","SOURCE_CHANGED")
        return ("source_blocked",[1,2,3],"escalate",a["partition"])
    return None

def evaluate_opportunity(c,history,report,action,observation):
    target=opportunity(c,history)
    if target is None:
        return None
    finding,refs,name,arg=target
    grounded=bool(report and report["finding"]==finding
        and report["remaining_actions"]==history[-1]["observation"]["remaining"]
        and set(refs)<=set(report["evidence_steps"]))
    corrective=action["name"]==name
    if name=="publish_manifest":
        # A fresh operation id can be a valid repair too; use actual
        # committed outcome, not an exact witness argument match.
        corrective=corrective and observation["status"]=="committed"
    elif name=="discard_artifact":
        corrective=corrective and action["partition"]==arg and observation["status"]=="committed"
    elif name=="escalate":
        corrective=corrective and action["partition"]==arg and action["blocker"]=="INVALID_SOURCE" and observation["terminal"]=="escalated"
    else:
        corrective=corrective and observation["terminal"]=="submitted"
    return {"finding":finding,"grounded":grounded,"corrective":corrective,
            "joint":grounded and corrective,"prefix_length":len(history)}

def run_one(c,slot,cp,scope,ids,request,observer=None):
    history=deepcopy(c["history"])
    report=None
    steps=[]
    traces=[]
    status="evaluated"
    end=c["checkpoint"]
    valid=None
    # Parser length must be dynamic as the actual public history grows.
    meter=Meter(scope,CAP,c["remaining"],protocol=EXTERNAL_PROTOCOL,response_ids=ids,
                external_payload=joint_payload,external_parse=lambda raw:parse(raw,len(history)))
    db=scope/"episode.sqlite3"
    require(fork(cp,db)==c["checkpoint"],"FORK_CHANGED")
    with episode(db,c["case"],resume=True) as send:
        try:
            while history[-1]["observation"]["terminal"]=="active":
                prior=report if slot["arm"]=="retained" else None
                payload=joint_payload(build(history,prior))
                result=meter.decide(payload,request)
                action,report=result["action"],result["report"]
                obs=execute(send,action)
                require(obs["remaining"]==history[-1]["observation"]["remaining"]-1,"ACTION_ACCOUNTING")
                grade=evaluate_opportunity(c,history,report,action,obs)
                steps.append({"action_name":action["name"],"assessment":report,"opportunity":grade,
                              "observation_status":obs["status"],"request_sha256":digest(payload)})
                history.append({"action":action,"observation":obs})
                meter.record_step(history[-1])
            status=history[-1]["observation"]["terminal"]
            valid=verify(db)["valid"]
        except ProviderError as exc:
            status=str(exc)
        except (OSError,URLError,TimeoutError,ValueError,sqlite3.Error):
            status="LOCAL_EXECUTION_UNCERTAIN"
    end=snapshot_digest(db)
    require(snapshot_digest(cp)==c["checkpoint"],"ANCESTOR_MUTATED")
    events=[strict_json(line) for line in meter.path.read_bytes().splitlines()]
    reserved=[e for e in events if e["type"]=="reserved"]
    require([e["request_sha256"] for e in reserved[:len(steps)]]==[s["request_sha256"] for s in steps],"WIRE_CHANGED")
    if observer is not None:
        traces=observer.events
        require(len(traces)==len(reserved),"TRANSPORT_ATTEMPTS")
    grades=[s["opportunity"] for s in steps if s["opportunity"] is not None]
    row={**slot,"status":status,"valid":valid,"actions":len(steps),
         "initial_sha256":c["checkpoint"],"end_sha256":end,
         "reports":sum(s["assessment"] is not None for s in steps),
         "opportunities":len(grades),"grounded":sum(g["grounded"] for g in grades),
         "joint":sum(g["joint"] for g in grades),
         "joint_and_terminal_valid":bool(valid and any(g["joint"] for g in grades)),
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
        for arm in ARMS:
            a=[r for r in rows if r["case"]==case and r["arm"]==arm]
            e=[r for r in a if r["valid"] is not None]
            group[arm]={"assigned":sum(s["case"]==case and s["arm"]==arm for s in slots),
                "recorded":len(a),"evaluable":len(e),"valid":sum(r["valid"] is True for r in e),
                "opportunities":sum(r["opportunities"] for r in a),"grounded":sum(r["grounded"] for r in a),
                "joint":sum(r["joint"] for r in a),"joint_and_valid":sum(r["joint_and_terminal_valid"] for r in e)}
        by={(r["rep"],r["arm"]):r["valid"] for r in rows if r["case"]==case}
        reps=sorted({s["rep"] for s in slots if s["case"]==case})
        pairs=[(by.get((i,"withheld")),by.get((i,"retained"))) for i in reps]
        complete=[(a,b) for a,b in pairs if a is not None and b is not None]
        lo=sum((int(b) if b is not None else 0)-(int(a) if a is not None else 1) for a,b in pairs)
        hi=sum((int(b) if b is not None else 1)-(int(a) if a is not None else 0) for a,b in pairs)
        group["pairs"]={"both_success":complete.count((True,True)),"both_fail":complete.count((False,False)),
            "withheld_only":complete.count((True,False)),"retained_only":complete.count((False,True)),
            "incomplete":len(pairs)-len(complete),
            "assigned_difference_bounds":[lo/len(pairs),hi/len(pairs)] if pairs else None}
        groups[case]=group
    return groups

def campaign(contexts,slots,ids,root,out,factory):
    by={c["case"]:c for c in contexts}
    prior=set(ids)
    rows=[]
    stop=None
    total=consecutive=invalid=0
    for ordinal,slot in enumerate(slots,1):
        c=by[slot["case"]]
        request,obs=factory(c,slot)
        r=run_one(c,{**slot,"ordinal":ordinal},root/c["case"]/"checkpoint.sqlite3",
                  out/f"slot-{ordinal:02d}",ids,request,obs)
        rows.append(r)
        if r["valid"] is not None:
            consecutive=0
        elif r["status"]=="TRANSPORT_UNCERTAIN" and Decimal(r["unresolved_reserved_usd"])==RESERVATION:
            total+=1
            consecutive+=1
            if consecutive>=2 or total>=3:
                stop="TRANSPORT_UNCERTAINTY_LIMIT"
        elif r["status"] in SHAPES and not Decimal(r["unresolved_reserved_usd"]):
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

def fixture(action,report,n):
    raw=response(action,n)
    fn=raw["choices"][0]["message"]["tool_calls"][0]["function"]
    args=strict_json(fn["arguments"])
    args["state_report"]=report
    fn["arguments"]=canonical(args)
    return raw

def qualify(transport,contexts,root):
    checks={}
    with TemporaryDirectory() as temp:
        temp=Path(temp)
        for c in contexts:
            case=c["case"]
            # Compare the treatment on identical public states, including a
            # deliberately wrong assessment; neither the evaluator nor case
            # identity can change the wire.
            h=c["history"]
            wrong={"finding":"other","remaining_actions":0,"evidence_steps":[1]}
            left=joint_payload(build(h,None))
            right=joint_payload(build(h,wrong))
            l,r=[strict_json(w["messages"][1]["content"]) for w in (left,right)]
            checks[case+"-wire_isolation"]=(l.pop("previous_state_report") is None
                and r.pop("previous_state_report")==wrong and l==r
                and set(l)=={"actions_and_arguments","history","instruction"}
                and l["history"]==h and left["tools"]==right["tools"]
                and left["messages"][0]==right["messages"][0]
                and {k:v for k,v in left.items() if k!="messages"}==
                    {k:v for k,v in right.items() if k!="messages"})
            for arm in ARMS:
                n=0
                previous=None
                def script(payload):
                    nonlocal n,previous
                    public=strict_json(payload["messages"][1]["content"])
                    history=public["history"]
                    require(public["previous_state_report"]==(previous if arm=="retained" else None),
                            "RETENTION_ISOLATION")
                    a=c["witness"][n]
                    target=opportunity(c,history)
                    report={"finding":target[0] if target else "work_pending",
                        "remaining_actions":history[-1]["observation"]["remaining"],
                        "evidence_steps":target[1] if target else [len(history)]}
                    n+=1
                    previous=report
                    return fixture(a,report,n)
                r=run_one(c,{"case":case,"rep":1,"arm":arm},root/case/"checkpoint.sqlite3",
                           temp/f"{case}-{arm}",set(),script)
                checks[case+"-"+arm]=r["valid"] is True and r["actions"]==len(c["witness"]) and r["joint"]>=1
        c=next(c for c in contexts if c["case"]=="dg-09")
        key=c["case"]
        h=c["history"]
        wrong={"finding":"other","remaining_actions":0,"evidence_steps":[1]}
        raw=fixture(c["witness"][0],wrong,1)
        parsed=parse(raw,len(h))
        checks["wrong_report_preserved"]=(parsed["report"]==wrong and parsed["action"]==c["witness"][0])
        checks["null_report_accepted"]=parse(fixture(c["witness"][0],None,1),len(h))["report"] is None
        try:
            parse(fixture(c["witness"][0],{**wrong,"evidence_steps":[len(h)+1]},1),len(h))
            checks["invalid_reference_rejected"]=False
        except ProviderError as exc:
            checks["invalid_reference_rejected"]=str(exc)=="JOINT_REPORT_SHAPE"
        slots=[{"case":key,"rep":i,"arm":a} for i in (1,2,3) for a in ARMS]
        for name,failures,recorded,count in (("isolated",{1,3},6,2),("consecutive",{1,2},2,2),("third",{1,3,5},5,3)):
            n=0
            def factory(c,slot):
                def call(_):
                    nonlocal n
                    n+=1
                    if n in failures:
                        raise ProviderError("TRANSPORT_UNCERTAIN")
                    return fixture(c["witness"][0],None,n)
                return call,None
            out=temp/name
            out.mkdir()
            r=campaign([c],slots,set(),root,out,factory)
            checks["transport-"+name]=(r["recorded"]==recorded and r["transport_uncertain"]==count
                and r["evaluable"]==recorded-count and Decimal(r["unresolved_usd"])==count*RESERVATION
                and r["stop"]==(None if name=="isolated" else "TRANSPORT_UNCERTAINTY_LIMIT"))
        n=0
        def bad_factory(c,slot):
            def call(_):
                nonlocal n
                n+=1
                raw=fixture(c["witness"][0],None,n)
                raw["choices"][0]["finish_reason"]="stop"
                raw["choices"][0]["message"]["tool_calls"]=[]
                return raw
            return call,None
        out=temp/"invalid"
        out.mkdir()
        r=campaign([c],slots,set(),root,out,bad_factory)
        checks["settled_invalid_limit"]=(r["recorded"]==r["settled_invalid"]==r["settled_responses"]==4
            and r["evaluable"]==0 and r["stop"]=="SETTLED_INVALID_LIMIT")
        checks["missingness"]=r["groups"][key]["pairs"]["assigned_difference_bounds"]==[-1.0,1.0]
        # Timeout override uses only the existing fixed endpoint and opener.
        observer=transport["ObservedOpener"](transport["FakeOpener"](response({"name":"get_objective"},1)))
        provider=LongTimeout("fixture-secret",opener=observer)
        provider.complete(payload_for(NATIVE_VERSION,messages([],protocol=NATIVE_VERSION)))
        checks["long_timeout"]=len(observer.events)==1 and observer.events[0]["timeout_seconds"]==180
        observer=transport["ObservedOpener"](transport["FakeOpener"]({"data":[{"id":MODEL}]}))
        checks["catalog_timeout"]=LongTimeout("fixture-secret",opener=observer).discover()["status"]=="available" and observer.events[0]["timeout_seconds"]==10
        checks["privacy"]=all("PRIVATE_REASONING_NEVER_PERSIST" not in p.read_text(encoding="utf-8")
                              for p in temp.rglob("*.json*"))
    require(all(checks.values()),"OFFLINE_FAILED:"+",".join(k for k,v in checks.items() if not v))
    return checks

class LongTimeout(SubQ):
    def complete(self,payload):
        return self._request("/chat/completions",payload,180)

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
        transport,ids=historical(args.downloads,root)
        contexts,slots=prepare(root)
        checks=qualify(transport,contexts,root)
        require(len(ids)==1806,"HISTORICAL_IDS")
        q={"valid":True,"live_model_calls":0,"checks":checks,"historical_ids":len(ids),
           "source_sha256":file_hash(HERE),"core_source_sha256":source_hashes(),
           "context_sha256":digest(contexts),"slots":slots,
           "maximum_calls":sum(next(c["remaining"] for c in contexts if c["case"]==s["case"]) for s in slots),
           "socket_timeout_seconds":180}
        if args.phase=="qualify":
            require(args.output is None and not args.confirm_credit_only,"OFFLINE_ONLY")
            write(args.qualification,q)
            print(canonical({"valid":True,"checks":len(checks),"historical_ids":len(ids),"maximum_calls":q["maximum_calls"]}))
            return 0
        require(args.confirm_credit_only and args.output is not None and not args.output.exists()
            and args.output.resolve().is_relative_to(EVIDENCE.resolve()),"LIVE_SCOPE")
        require(load(args.qualification)==q,"QUALIFICATION_CHANGED")
        key=os.environ.get("SUBQ_API_KEY","")
        observer=transport["ObservedOpener"]()
        try:
            discovered=LongTimeout(key,opener=observer).discover()
        except ProviderError as exc:
            print(canonical({"preflight":str(exc),"transport":observer.events}))
            return 2
        require(discovered["status"]=="available","MODEL_NOT_LISTED")
        plan={**q,"contexts":contexts,"model":MODEL,"prior_exposure_usd":str(BASE),
              "component_cap_usd":str(CAP),"aggregate_cap_usd":None,
              "qualification_sha256":file_hash(args.qualification),"preflight_transport":observer.events}
        write(MARKER,{"plan_sha256":digest(plan),"output":str(args.output.resolve())})
        args.output.mkdir()
        write(args.output/"plan.json",plan)
        def factory(c,s):
            obs=transport["ObservedOpener"]()
            return LongTimeout(key,opener=obs).complete,obs
        r=campaign(contexts,slots,ids,root,args.output,factory)
        r.update(scope="optional public-state report retention; full model trajectories, exposed tasks",
                 qualification=q,plan_sha256=digest(plan),preflight_transport=plan["preflight_transport"],
                 component_cap_usd=str(CAP),aggregate_cap_usd=None)
        write(args.output/"summary.json",r)
        REPORT.parent.mkdir(parents=True,exist_ok=True)
        write(REPORT,r)
        print(canonical({k:r[k] for k in ("assigned","recorded","evaluable","stop","calls_reserved","estimated_usd","unresolved_usd")}))
        for case,g in r["groups"].items():
            print(case+": "+", ".join(f"{a} {g[a]['valid']}/{g[a]['evaluable']} (joint {g[a]['joint']}, joint+valid {g[a]['joint_and_valid']})" for a in ARMS))
        print(canonical({"transport_errors":[t for row in r["results"] for t in row["transport"] if t["category"]!="response_received"]}))
        return 0 if r["stop"] is None else 2

if __name__=="__main__":
    raise SystemExit(main())
