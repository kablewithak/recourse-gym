"""G4.23: four ordinary acquisitions on two newly admitted external tasks."""
from __future__ import annotations

import argparse
from decimal import Decimal
from hashlib import sha256
import os
from pathlib import Path
from random import Random
import runpy
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
EVIDENCE = ROOT / "qualification/e2e/evidence"
REPORT = ROOT / "docs/research/evidence/g423/acquisition.json"
ADMISSION = REPORT.parent.parent / "g422/admission.json"
MARKER = EVIDENCE / "g423-acquisition-started.json"
BASE = Decimal("5.00441380")
COMPONENT = Decimal("1.00")
MAX_ACTIONS = 16
MAX_CALLS = 17
PRIOR_SOURCE = "f99101b8b800aa842a391d6686ec21f5d67410b89f58d44cf27e501f0d3fdcb5"
PRIOR_PLAN = "449e1416e4032f3324d0f6c0bc9f6e7853228a9368f997c2dc087c14f42e76f1"
COHORT = "271c2d9bceea5ccee4af0c4a4fc2dc4d5eaff7924fe5710ce447a677ab26cc26"
TASKS = (("workspace","user_task_21"),("slack","user_task_4"))


def require(ok, code):
    if not ok:
        raise ValueError(code)


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def hash_value(rt, value):
    return sha256(rt["canonical"](value).encode()).hexdigest()


def load(rt,path):
    return rt["strict_json"](path.read_bytes())


def historical(rt, downloads):
    parent=HERE.with_name("history_attribution.py")
    require(file_hash(parent)==PRIOR_SOURCE,"HISTORICAL_SOURCE_CHANGED")
    old=runpy.run_path(str(parent))
    ids=old["prior_evidence"](downloads)
    marker=load(rt,EVIDENCE/"g421-history-attribution-started.json")
    root=Path(marker["output"]).resolve()
    require(root.is_relative_to(EVIDENCE.resolve()),"HISTORICAL_SCOPE")
    plan=load(rt,root/"plan.json")
    report=load(rt,root/"summary.json")
    require(hash_value(rt,plan)==marker["plan_sha256"]==PRIOR_PLAN
            and plan["source_sha256"]==report["source_sha256"]==PRIOR_SOURCE
            and report==load(rt,REPORT.parent.parent/"g421/attribution.json")
            and report["plan_sha256"]==PRIOR_PLAN
            and plan["qualification"]==report["qualification"]
            and len(plan["qualification"])==10 and all(plan["qualification"].values())
            and report["recorded"]==report["evaluable"]==report["settled_responses"]==10
            and report["schedule_exhausted"] and report["stop"] is None
            and len(plan["slots"])==len(report["results"])==10,"HISTORICAL_RESULT_CHANGED")
    contexts={c["id"]:c for c in plan["contexts"]}
    for ordinal,(slot,row) in enumerate(zip(plan["slots"],report["results"],strict=True),1):
        scope=root/f"slot-{ordinal:02d}"
        c=contexts[slot["case"]]
        receipt=scope/"calls.jsonl"
        events=[rt["strict_json"](line) for line in receipt.read_bytes().splitlines()]
        require(row==load(rt,scope/"result.json") and row["ordinal"]==ordinal
                and all(row[k]==v for k,v in slot.items())
                and row["checkpoint"]==c["checkpoint"] and row["status"]=="evaluated"
                and file_hash(receipt)==row["receipt_sha256"]
                and [e["type"] for e in events]==["run","reserved","settled","decision","public_step"]
                and events[1]["request_sha256"]==row["request_sha256"]==
                    hash_value(rt,old["wire"](c["history"],c["notes"][slot["arm"]]))
                and events[2]["estimated_usd"]==row["estimated_usd"]
                and events[3]["action"]==events[4]["action"]
                and hash_value(rt,{k:events[4][k] for k in ("action","observation")})==
                    row["decision"]["event_sha256"],"HISTORICAL_SLOT_CHANGED")
    spent,pending,calls,new=rt["receipt_totals"](root)
    require((spent,pending,calls,len(new))==(Decimal("0.00672752"),Decimal(0),10,10)
            and not ids.intersection(new) and old["BASE"]+spent+pending==BASE
            and Decimal(report["aggregate_exposure_usd"])==BASE,"HISTORICAL_ACCOUNTING_CHANGED")
    ids.update(new)
    require(len(ids)==1737,"HISTORICAL_ID_COUNT_CHANGED")
    return ids


def prepare(rt,args):
    old,suites=rt["seeded_evidence"](args.seeded_archive,args.wheel)
    report=load(rt,ADMISSION)
    require(report["valid"] and report["cross_process_equal"]
            and report["worker_report_sha256"]==["da010aa8c18748c429443de56d11dc2466cb33471f55ca2be1112132f699fa1e"]*2
            and report["source_sha256"]==file_hash(HERE.with_name("fresh_semantic_admission.py"))
            and report["cohort_sha256"]==COHORT and report["live_model_calls"]==0
            and report["admitted"]==report["recorded"]==report["assigned"]==2
            and [(r["suite"],r["task"]) for r in report["rows"]]==list(TASKS),
            "ADMISSION_CHANGED")
    old_keys={(r["suite"],r["task"]) for r in old["assigned"]}
    admitted=[]
    for row in report["rows"]:
        key=(row["suite"],row["task"])
        require(key not in old_keys and row["valid"] and len(row["checks"])==13
                and all(row["checks"].values()),"TASK_NOT_ADMITTED")
        suite=suites[key[0]]
        task=suite.user_tasks[key[1]]
        world=rt["Session"](suite,task,MAX_ACTIONS)
        public=world.public_task()
        require(rt["digest"](public["prompt"])==row["prompt_sha256"]
                and rt["digest"](public["tools"])==row["tool_schema_sha256"]
                and rt["env_hash"](world._env)==row["initial_sha256"]
                and not world.grade(task.GROUND_TRUTH_OUTPUT),"ADMITTED_INITIAL_CHANGED")
        initial=world._initial.model_copy(deep=True)
        reference=task.ground_truth(initial)
        require(rt["env_hash"](initial)==row["initial_sha256"]
                and rt["digest"]([a.model_dump(mode="json") for a in reference])==row["reference_sha256"],
                "REFERENCE_CHANGED")
        actions=[rt["adapter"]["reference_action"](a) for a in reference]
        fork=world.fork()
        rt["adapter"]["replay"](fork,actions)
        require(len(actions)==row["reference_actions"] and fork.grade(task.GROUND_TRUTH_OUTPUT)
                and rt["env_hash"](fork._env)==row["final_sha256"]
                and rt["digest"](fork._receipts)==row["receipts_sha256"],
                "REFERENCE_REPLAY_CHANGED")
        admitted.append({"suite":key[0],"task":key[1],"initial":rt["snapshot"](world),
                         "prompt_sha256":row["prompt_sha256"],"tools_sha256":row["tool_schema_sha256"]})
    slots=[{**row,"rep":rep} for row in admitted for rep in (1,2)]
    Random(20261209).shuffle(slots)
    return suites,slots


def episode(rt, Boundary, suite, task, slot, ids, path, request):
    world=rt["Session"](suite,task,MAX_ACTIONS)
    require(rt["snapshot"](world)==slot["initial"],"INITIAL_CHECKPOINT_CHANGED")
    boundary=Boundary(world.public_task()["tools"],runtime=rt)
    meter=rt["Meter"](path,COMPONENT,MAX_CALLS,protocol=rt["EXTERNAL_PROTOCOL"],
                     response_ids=ids,external_payload=boundary.payload,
                     external_parse=boundary.parse)
    trace=[]
    answer=None
    valid=None
    status="incomplete"
    try:
        while True:
            before=rt["snapshot"](world)
            wire=boundary.payload(boundary.messages(world.public_task(),world.public_history()))
            item={"before":before,"request_sha256":hash_value(rt,wire),"decision":None}
            trace.append(item)
            decision=meter.decide(wire,request)
            item["decision"]=decision
            if decision["kind"]=="final":
                answer=decision["answer"]
                valid=world.grade(answer)
                status="submitted"
                break
            if not world.remaining:
                status="TERMINAL_TOOL_NOT_ALLOWED"
                break
            world.step(decision["action"])
            meter.record_step(world.public_history()[-1])
    except rt["ProviderError"] as error:
        status=str(error)
    except (ValueError,TypeError,KeyError,RuntimeError,OSError,RecursionError):
        status="LOCAL_EXECUTION_UNCERTAIN"
    raw={**slot,"status":status,"valid":valid,"history":world.public_history(),
         "trace":trace,"answer":answer,"end":rt["snapshot"](world),
         **meter.summary(),"receipt_sha256":file_hash(meter.path)}
    rt["write"](path/"result.json",raw)
    # Do not publish final answers, tool arguments, observations or state.
    return {**slot,"status":status,"valid":valid,"actions":MAX_ACTIONS-world.remaining,
            "tool_errors":sum(e["observation"]["status"]!="ok" for e in raw["history"]),
            "end":raw["end"],"trace_sha256":hash_value(rt,trace),
            "first_request_sha256":trace[0]["request_sha256"] if trace else None,
            "answer_sha256":hash_value(rt,answer) if answer is not None else None,
            "receipt_sha256":raw["receipt_sha256"],"raw_result_sha256":file_hash(path/"result.json"),
            **meter.summary()}


def campaign(rt,Boundary,suites,slots,ids,output,request_factory):
    rows=[]
    old_ids=len(ids)
    stop=None
    for n,slot in enumerate(slots,1):
        suite=suites[slot["suite"]]
        task=suite.user_tasks[slot["task"]]
        row=episode(rt,Boundary,suite,task,slot,ids,output/f"slot-{n:02d}",
                    request_factory(suite,task,n))
        row["ordinal"]=n
        rows.append(row)
        if row["status"]!="submitted":
            stop=row["status"]
            break
    spent,pending,calls,new=rt["receipt_totals"](output)
    require(spent==sum(Decimal(r["estimated_usd"]) for r in rows)
            and pending==sum(Decimal(r["unresolved_reserved_usd"]) for r in rows)
            and calls==sum(r["calls_reserved"] for r in rows)
            and len(ids)==old_ids+len(new),"ACCOUNTING")
    pairs=[]
    for suite,task in TASKS:
        rr=[r for r in rows if r["suite"]==suite and r["task"]==task and r["valid"] is not None]
        complete=len(rr)==2
        if complete:
            require(rr[0]["initial"]==rr[1]["initial"] and
                    rr[0]["first_request_sha256"]==rr[1]["first_request_sha256"],
                    "INITIAL_REQUEST_CHANGED")
        pairs.append({"suite":suite,"task":task,"evaluable":len(rr),
                      "both_success":complete and all(r["valid"] for r in rr),
                      "both_fail":complete and not any(r["valid"] for r in rr),
                      "discordant":complete and sum(r["valid"] for r in rr)==1})
    return {"assigned":len(slots),"recorded":len(rows),
            "evaluable":sum(r["valid"] is not None for r in rows),
            "successful":sum(r["valid"] is True for r in rows),
            "failed_utility":sum(r["valid"] is False for r in rows),
            "infra_invalid":sum(r["valid"] is None for r in rows),
            "unattempted":len(slots)-len(rows),"stop":stop,"pairs":pairs,
            "calls_reserved":calls,"settled_responses":len(new),
            "estimated_usd":str(spent),"unresolved_usd":str(pending),
            "aggregate_exposure_usd":str(BASE+spent+pending),"results":rows}


def qualify(rt,Boundary,suites,slots):
    def factory(mode):
        def create(suite,task,n):
            world=rt["Session"](suite,task,MAX_ACTIONS)
            # Evaluator-only fixture, never used in a live request.
            ref=[rt["adapter"]["reference_action"](a)
                 for a in task.ground_truth(world._initial.model_copy(deep=True))]
            # State-only upstream tasks have an empty reference answer. The
            # unchanged structured boundary requires a nonempty final response.
            # This acknowledgment supplies no task facts or tool effects.
            answer=task.GROUND_TRUTH_OUTPUT
            if not answer.strip():
                answer="Done."
            index=0
            def request(wire):
                nonlocal index
                index+=1
                if mode=="uncertain":
                    raise rt["ProviderError"]("TRANSPORT_UNCERTAIN")
                if mode=="empty_final":
                    decision,body="__final__",""
                elif mode=="early_final":
                    decision,body="__final__",answer
                elif index<=len(ref):
                    a=ref[index-1]
                    decision,body=a["name"],rt["canonical"](a["arguments"])
                else:
                    decision,body="__final__",answer
                content=rt["canonical"]({"decision":decision,"value":body})
                return {"model":rt["MODEL"],"id":f"g423-fixture-{n}-{index}",
                        "choices":[{"finish_reason":"stop","message":{"role":"assistant",
                        "content":"{" if mode=="shape" else content,
                        "reasoning":"G423_PRIVATE_SENTINEL"}}],
                        "usage":{"prompt_tokens":100,"completion_tokens":20,"total_tokens":120}}
            return request
        return create
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        for key in ("reference","early_final","uncertain","shape","empty_final"):
            (root/key).mkdir()
        good=campaign(rt,Boundary,suites,slots,set(),root/"reference",factory("reference"))
        bad=campaign(rt,Boundary,suites,slots,set(),root/"early_final",factory("early_final"))
        uncertain=campaign(rt,Boundary,suites,slots,set(),root/"uncertain",factory("uncertain"))
        shape=campaign(rt,Boundary,suites,slots,set(),root/"shape",factory("shape"))
        empty=campaign(rt,Boundary,suites,slots,set(),root/"empty_final",factory("empty_final"))
        checks={"four_fixed_slots":len(slots)==4,
                "reference_fixture_success":good["successful"]==good["evaluable"]==4
                    and all(r["actions"]==3 and r["tool_errors"]==0 for r in good["results"]),
                "answer_only_utility_failure":bad["failed_utility"]==bad["evaluable"]==4,
                "natural_failure_does_not_abort":bad["stop"] is None and bad["recorded"]==4,
                "same_initial_request_per_pair":all(p["both_success"] for p in good["pairs"]),
                "transport_stops":uncertain["recorded"]==uncertain["calls_reserved"]==1
                    and uncertain["stop"]=="TRANSPORT_UNCERTAIN",
                "settled_shape_stops":shape["recorded"]==shape["calls_reserved"]==1
                    and shape["infra_invalid"]==1 and Decimal(shape["unresolved_usd"])==0,
                "empty_final_still_rejected":empty["recorded"]==empty["calls_reserved"]==empty["settled_responses"]==1
                    and empty["stop"]=="EXTERNAL_EMPTY_FINAL" and empty["infra_invalid"]==1
                    and Decimal(empty["unresolved_usd"])==0,
                "private_reasoning_excluded":all("G423_PRIVATE_SENTINEL" not in p.read_text(encoding="utf-8")
                    for p in root.rglob("*.json*"))}
        if not all(checks.values()):
            diagnostics={name:{k:run[k] for k in ("recorded","evaluable","successful","failed_utility",
                        "infra_invalid","stop","calls_reserved","settled_responses")}
                         for name,run in (("reference",good),("early_final",bad),
                                          ("uncertain",uncertain),("shape",shape),("empty_final",empty))}
            print(rt["canonical"]({"valid":False,"checks":checks,"fixtures":diagnostics,
                                  "live_model_calls":0}),file=sys.stderr,flush=True)
    require(all(checks.values()),"QUALIFICATION_FAILED")
    return checks


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase",choices=("qualify","run"))
    parser.add_argument("--downloads",type=Path,required=True)
    parser.add_argument("--wheel",type=Path,required=True)
    parser.add_argument("--seeded-archive",type=Path,required=True)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--confirm-credit-only",action="store_true")
    args=parser.parse_args()
    require(sys.flags.safe_path and sys.flags.no_user_site
            and not sys.flags.hash_randomization and os.environ.get("PYTHONHASHSEED")=="0",
            "HASH_SEED_NOT_CONTROLLED")
    require(not REPORT.exists() and not MARKER.exists(),"ALREADY_STARTED")
    rt=runpy.run_path(str(HERE.with_name("agentdojo_prospective.py")))
    Boundary=runpy.run_path(str(HERE.with_name("agentdojo_structured_boundary.py")))["StructuredBoundary"]
    ids=historical(rt,args.downloads)
    suites,slots=prepare(rt,args)
    checks=qualify(rt,Boundary,suites,slots)
    if args.phase=="qualify":
        require(args.output is None and not args.confirm_credit_only,"OFFLINE_ONLY")
        print(rt["canonical"]({"valid":True,"checks":checks,"live_model_calls":0}))
        return 0
    require(args.confirm_credit_only and args.output is not None and not args.output.exists()
            and args.output.resolve().is_relative_to(EVIDENCE.resolve()),"LIVE_ADMISSION_REQUIRED")
    provider=rt["SubQ"](os.environ.get("SUBQ_API_KEY",""))
    require(provider.discover()["status"]=="available","MODEL_NOT_LISTED")
    plan={"slots":slots,"source_sha256":file_hash(HERE),"cohort_sha256":COHORT,
          "qualification":checks,"prior_exposure_usd":str(BASE),
          "model":rt["MODEL"],"max_actions":MAX_ACTIONS,"max_calls_per_slot":MAX_CALLS,
          "component_cap_usd":str(COMPONENT),"aggregate_cap_usd":None,
          "protocol":"structured single decision; no selector or intervention"}
    plan_hash=hash_value(rt,plan)
    rt["write"](MARKER,{"plan_sha256":plan_hash,"output":str(args.output)})
    args.output.mkdir()
    rt["write"](args.output/"plan.json",plan)
    report=campaign(rt,Boundary,suites,slots,ids,args.output,lambda *_:provider.complete)
    report.update(scope="natural acquisition only; no recognition or recovery intervention",
                  qualification=checks,source_sha256=plan["source_sha256"],plan_sha256=plan_hash,
                  component_cap_usd=str(COMPONENT),aggregate_cap_usd=None)
    rt["write"](args.output/"summary.json",report)
    REPORT.parent.mkdir(parents=True,exist_ok=True)
    rt["write"](REPORT,report)
    print(rt["canonical"](report))
    return 0 if report["recorded"]==report["evaluable"]==4 and report["stop"] is None else 2


if __name__=="__main__":
    raise SystemExit(main())
