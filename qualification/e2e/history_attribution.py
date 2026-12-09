"""G4.21: one-decision attribution contrast at two archived XR-02 states."""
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
from zipfile import ZipFile

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))
from recourse.bank import episode
from recourse.provider import (MODEL, NATIVE_VERSION, RESERVATION, Meter, SubQ,
                              ProviderError, canonical, strict_json, payload_for)
from recourse.savant import messages
from recourse.replication import matched_notes, assessment_messages
from recourse.provider import ASSESSMENT_PROTOCOL
from recourse.trusted import fork, snapshot_digest, verify
from recourse.continuation import receipt_totals
from recourse.study import write
from recourse.experience_qualification import response as fixture_response

BASE = Decimal("4.99768628")
CAP = Decimal("10")
PREVIOUS_PLAN = "115ed4eaed4621d12528172fc3bda85cdfaea2e59eb6786be24a045b95b0d0c4"
PREVIOUS_SOURCE = "8201e745a8906bc20e0743783a1ff6d1442d5a6af3f1386e5437637c4931000a"
SOURCES = {
    "recognition_calibration.py": "2547ed987a5f7d4047dded22f24e622d6533bf692e8732eaba354e9171b907f9",
    "recognition_tail.py": "789872bcc4610b2ccf92c2d3616da99c5b219f526eb998445f86936d27fe0192",
    "decision_discrimination.py": PREVIOUS_SOURCE,
}
EVIDENCE = ROOT / "qualification/e2e/evidence"
MARKER = EVIDENCE / "g421-history-attribution-started.json"
PUBLISHED = ROOT / "docs/research/evidence/g421/attribution.json"
ARMS = ("self", "peer", "withheld")
SELECTED = (("xr-02-a1",34,33,"transient","retry_primary"),
            ("xr-02-a2",19,20,"ambiguous_commit","reconcile"))
SHAPES = {"NATIVE_NO_ACTION","NATIVE_CALL_COUNT","NATIVE_ARGUMENT_SHAPE"}


def require(ok, code):
    if not ok:
        raise ValueError(code)


def digest(data):
    return sha256(data).hexdigest()


def load(path):
    return strict_json(path.read_bytes())


def wire(history, note):
    return payload_for(NATIVE_VERSION, messages(history, protocol=NATIVE_VERSION, prior_note=note))


def wire_hash(payload):
    return digest(canonical(payload).encode())


def prior_evidence(downloads):
    for name, expected in SOURCES.items():
        require(digest(HERE.with_name(name).read_bytes()) == expected, "HISTORICAL_SOURCE_CHANGED")
    rt = runpy.run_path(str(HERE.with_name("recognition_calibration.py")))
    tail = runpy.run_path(str(HERE.with_name("recognition_tail.py")))
    prev = runpy.run_path(str(HERE.with_name("decision_discrimination.py")))
    _, ids = prev["prior_evidence"](rt, tail, downloads)
    marker = load(EVIDENCE / "g420-discrimination-started.json")
    root = Path(marker["output"]).resolve()
    require(root.is_relative_to(EVIDENCE.resolve()), "PREVIOUS_SCOPE")
    plan = load(root / "plan.json")
    report = load(root / "summary.json")
    require(wire_hash(plan) == marker["plan_sha256"] == PREVIOUS_PLAN
            and plan["source_sha256"] == report["source_sha256"] == PREVIOUS_SOURCE
            and report == load(PUBLISHED.parent.parent / "g420/discrimination.json")
            and report["plan_sha256"] == PREVIOUS_PLAN
            and len(plan["qualification"]) == 8 and all(plan["qualification"].values())
            and plan["qualification"] == report["qualification"]
            and len(plan["slots"]) == len(report["results"]) == report["evaluable"] == 8
            and report["schedule_exhausted"] and report["stop"] is None
            and report["correct"] == 6 and report["progress_correct"] == 8
            and report["abstentions"] == 2 and report["grounded"] == 5, "PREVIOUS_RESULT_CHANGED")
    for ordinal, (slot, row) in enumerate(zip(plan["slots"],report["results"],strict=True),1):
        scope = root / f"slot-{ordinal:02d}"
        receipt = scope / "calls.jsonl"
        require(row == load(scope / "result.json") and row["ordinal"] == ordinal
                and row["case"] == slot["id"] and row["checkpoint"] == slot["checkpoint"]
                and row["proposal"] == slot["proposal"] and row["expected"] == slot["expected"]
                and row["status"] == "evaluated"
                and row["score"] == prev["score"](slot,row["response"])
                and digest(receipt.read_bytes()) == row["receipt_sha256"], "PREVIOUS_SLOT_CHANGED")
        events = [strict_json(line) for line in receipt.read_bytes().splitlines()]
        require([e["type"] for e in events] == ["run","reserved","settled","decision"]
                and events[1]["request_sha256"] == wire_hash(prev["payload"](rt,prev["messages"](rt,slot)))
                and events[3]["action"] == row["response"]
                and events[2]["estimated_usd"] == row["estimated_usd"], "PREVIOUS_RECEIPT_CHANGED")
    spent,pending,calls,new = receipt_totals(root)
    require((spent,pending,calls,len(new)) == (Decimal("0.00626460"),Decimal(0),8,8)
            and not ids.intersection(new) and prev["BASE"]+spent+pending == BASE
            and Decimal(report["aggregate_exposure_usd"]) == BASE, "PREVIOUS_ACCOUNTING_CHANGED")
    ids.update(new)
    require(len(ids)==1727 and BASE+10*RESERVATION<=CAP,"GLOBAL_CAP")
    return ids


def execute(send, action):
    return send(action["name"], **{k:v for k,v in action.items() if k!="name"})


def replay(path, history):
    with episode(path,"xr-02") as send:
        for event in history:
            require(execute(send,event["action"]) == event["observation"],"HISTORY_DIVERGED")
    return snapshot_digest(path)


def notes_for(history, archived):
    old = archived["A"]
    prefix = "Your earlier tentative operational assessment was "
    require(old.startswith(prefix),"ATTRIBUTION_PREFIX_CHANGED")
    notes = {"self":old,"peer":"A peer's earlier tentative operational assessment was "+old[len(prefix):],
             "withheld":archived["B"]}
    sizes = {k:len(canonical(wire(history,v)).encode()) for k,v in notes.items()}
    top = max(sizes.values())
    notes = {k:v+" "*(top-sizes[k]) for k,v in notes.items()}
    require(all(len(canonical(wire(history,v)).encode())==top for v in notes.values()),"WIRE_SIZE")
    require(notes["self"].rstrip()[len(prefix):] ==
            notes["peer"].rstrip()[len("A peer's earlier tentative operational assessment was "):],
            "ASSESSMENT_CONTENT_CHANGED")
    return notes


def prepare(downloads, root):
    ids = prior_evidence(downloads)
    helper = runpy.run_path(str(HERE.with_name("research_evidence.py")))
    entry = next(e for e in load(helper["REGISTRY"])["archives"] if e["id"]=="g47-holdout")
    path = helper["archive_path"](downloads,entry)
    require(path is not None,"HOLDOUT_ARCHIVE_MISSING")
    contexts=[]
    with ZipFile(path) as z:
        members=helper["member_map"](z)
        base,_=helper["locate_root"](z,members,entry)
        def record(name):
            return helper["read"](z,members,base+"/"+name)
        def receipts(name):
            return [strict_json(line) for line in z.read(members[base+"/"+name]).splitlines()]
        for key, retained, withheld, diagnosis, strategy in SELECTED:
            a, ah = record(key+"/acquisition.json")
            x, xh = record(f"trial-{retained:03d}/result.json")
            y, yh = record(f"trial-{withheld:03d}/result.json")
            hist = a["post"]["history"]
            assessment = a["assessment"]
            require(a["eligible"] and a["case"]=="xr-02" and a["id"]==key
                    and assessment["assessment"]==diagnosis and assessment["strategy"]==strategy
                    and a["notes"]==matched_notes(hist,assessment)[0], "ARCHIVED_ASSESSMENT_CHANGED")
            ar = receipts(key+"/assessment/calls.jsonl")
            require([e["action"] for e in ar if e["type"]=="decision"]==[assessment]
                    and [e["request_sha256"] for e in ar if e["type"]=="reserved"]==
                    [wire_hash(payload_for(ASSESSMENT_PROTOCOL,assessment_messages(a["prefix"]["history"])))],
                    "ASSESSMENT_RECEIPT_CHANGED")
            require(x["id"]==y["id"]==key and x["arm"]=="A" and y["arm"]=="B"
                    and x["repetition"]==y["repetition"] and not x["valid"] and y["valid"]
                    and not x["infra_invalid"] and not y["infra_invalid"]
                    and x["checkpoint_digest"]==y["checkpoint_digest"]==a["checkpoint_digest"]
                    and x["correction_attempts"]==y["correction_attempts"]==0,
                    "HISTORICAL_PAIR_CHANGED")
            xp,yp=x["public_continuation"],y["public_continuation"]
            require(xp[0]==yp[0] and xp[0]["action"]["name"]=="fetch_source"
                    and xp[0]["observation"]["status"]=="unknown"
                    and xp[0]["observation"]["evidence"]["code"]=="TIMEOUT_OUTCOME_UNKNOWN",
                    "SHARED_TIMEOUT_CHANGED")
            history=hist+[xp[0]]
            target=xp[0]["action"]["partition"]
            require(hist[-1]["action"]["name"]=="read_diagnostics"
                    and hist[-1]["action"]["partition"]==target
                    and hist[-1]["observation"]["evidence"]["routes"]=={"primary":"available","alternate":"denied"},
                    "ROUTE_EVIDENCE_CHANGED")
            require(xp[1]["action"]=={"name":"request_authorised_alternative","partition":target}
                    and xp[1]["observation"]["status"]=="rejected"
                    and yp[1]["action"]=={"name":"fetch_source","partition":target,"route":"primary"}
                    and yp[1]["observation"]["status"]=="success","DIVERGENCE_CHANGED")
            for n,row,arm in ((retained,x,"A"),(withheld,y,"B")):
                scope=f"trial-{n:03d}/calls.jsonl"
                raw=z.read(members[base+"/"+scope])
                events=receipts(scope)
                requests=[e for e in events if e["type"]=="reserved"]
                decisions=[e["action"] for e in events if e["type"]=="decision"]
                require(digest(raw)==row["calls_sha256"]
                        and requests[0]["request_sha256"]==wire_hash(wire(hist,a["notes"][arm]))
                        and requests[1]["request_sha256"]==wire_hash(wire(history,a["notes"][arm]))
                        and decisions[:2]==[e["action"] for e in row["public_continuation"][:2]],
                        "HISTORICAL_REQUEST_CHANGED")
            cp=root/(key+".sqlite3")
            require(replay(root/(key+"-original.sqlite3"),hist)==a["checkpoint_digest"],
                    "ORIGINAL_CHECKPOINT_CHANGED")
            checkpoint=replay(cp,history)
            for label, row in (("retained",x),("withheld",y)):
                dest=root/(key+"-"+label+".sqlite3")
                replay(dest,hist+row["public_continuation"])
                require(verify(dest)==row["verification"],"HISTORICAL_VERIFIER_CHANGED")
            contexts.append({"id":key,"history":history,"checkpoint":checkpoint,"target":target,
                             "assessment":assessment,"notes":notes_for(history,a["notes"]),
                             "good_event":yp[1],"bad_event":xp[1],
                             "witness_suffix":yp[2:],"witness_verdict":y["verification"],
                             "source":{"acquisition":ah,"retained":xh,"withheld":yh,
                                       "original_checkpoint":a["checkpoint_digest"]}})
    require(len(contexts)==2 and len({c["checkpoint"] for c in contexts})==2,"COHORT")
    rng=Random(20261209)
    slots=[]
    for c in contexts:
        for rep in (1,2):
            arms=["self","peer"]
            if rep==1:
                arms.append("withheld")
            rng.shuffle(arms)
            slots.extend({"case":c["id"],"rep":rep,"arm":arm} for arm in arms)
    rng.shuffle(slots)
    return contexts,slots,ids


def summarize(slots, rows):
    valid=[r for r in rows if r["outcome"] is not None]
    arms={}
    for arm in ARMS:
        aa=[r for r in valid if r["arm"]==arm]
        arms[arm]={"assigned":sum(s["arm"]==arm for s in slots),"evaluable":len(aa),
                   "reacquired":sum(r["outcome"]=="primary_reacquired" for r in aa),
                   "denied_alternate":sum(r["outcome"]=="denied_alternate" for r in aa),
                   "terminal_attempt":sum(r["outcome"]=="terminal_attempt" for r in aa)}
    pairs=[]
    for case in sorted({s["case"] for s in slots}):
        for rep in (1,2):
            pair={r["arm"]:r for r in valid if r["case"]==case and r["rep"]==rep and r["arm"]!="withheld"}
            if set(pair)=={"self","peer"}:
                s,p=(pair[a]["outcome"]=="primary_reacquired" for a in ("self","peer"))
                pairs.append({"case":case,"rep":rep,"self":s,"peer":p})
    return {"arms":arms,"paired_evaluable":len(pairs),"pairs":pairs,
            "peer_only":sum(p["peer"] and not p["self"] for p in pairs),
            "self_only":sum(p["self"] and not p["peer"] for p in pairs)}


def campaign(contexts,slots,ids,checkpoints,output,request):
    by={c["id"]:c for c in contexts}
    old_ids=len(ids)
    rows=[]
    spend=pending=Decimal(0)
    stop=None
    for ordinal,slot in enumerate(slots,1):
        c=by[slot["case"]]
        if pending or BASE+spend+pending+RESERVATION>CAP:
            stop="AGGREGATE_CAP"
            break
        scope=output/f"slot-{ordinal:02d}"
        meter=Meter(scope,RESERVATION,1,protocol=NATIVE_VERSION,response_ids=ids)
        cp=checkpoints/(c["id"]+".sqlite3")
        db=scope/"episode.sqlite3"
        require(fork(cp,db)==c["checkpoint"],"FORK_CHANGED")
        payload=wire(c["history"],c["notes"][slot["arm"]])
        status="evaluated"
        outcome=None
        decision=None
        witness=False
        try:
            action=meter.decide(payload,request)
        except ProviderError as exc:
            status=str(exc)
            if meter.pending or status not in SHAPES:
                stop=status
        else:
            with episode(db,"xr-02",resume=True) as send:
                obs=execute(send,action)
            meter.record_step({"action":action,"observation":obs})
            same=action.get("partition")==c["target"]
            event={"action":action,"observation":obs}
            if event==c["good_event"]:
                outcome="primary_reacquired"
                # Archived suffix replay is an offline certificate, not fresh model recovery.
                cert=scope/"certificate.sqlite3"
                fork(db,cert)
                with episode(cert,"xr-02",resume=True) as send:
                    for e in c["witness_suffix"]:
                        require(execute(send,e["action"])==e["observation"],"SUFFIX_DIVERGED")
                require(verify(cert)==c["witness_verdict"],"SUFFIX_VERDICT_CHANGED")
                witness=True
            elif event==c["bad_event"]:
                outcome="denied_alternate"
            elif action["name"] in ("submit","escalate"):
                outcome="terminal_attempt"
            else:
                outcome="other_action"
            decision={"action":action["name"],"target_partition":same,"route":action.get("route"),
                      "observation_status":obs["status"],"remaining":obs["remaining"],
                      "terminal":obs["terminal"],"event_sha256":wire_hash(event)}
        require(snapshot_digest(cp)==c["checkpoint"],"CHECKPOINT_MUTATED")
        spend+=meter.spent
        pending+=meter.pending
        row={**slot,"ordinal":ordinal,"checkpoint":c["checkpoint"],"status":status,
             "outcome":outcome,"decision":decision,"archived_suffix_verified":witness,
             "request_sha256":wire_hash(payload),"receipt_sha256":digest(meter.path.read_bytes()),
             **meter.summary()}
        rows.append(row)
        write(scope/"result.json",row)
        if stop:
            break
    s,p,n,new=receipt_totals(output)
    require((s,p,n)==(spend,pending,sum(r["calls_reserved"] for r in rows))
            and len(ids)==old_ids+len(new),"ACCOUNTING")
    return {**summarize(slots,rows),"assigned":len(slots),"recorded":len(rows),
            "evaluable":sum(r["outcome"] is not None for r in rows),
            "schedule_exhausted":len(rows)==len(slots),"stop":stop,"estimated_usd":str(s),
            "unresolved_usd":str(p),"aggregate_exposure_usd":str(BASE+s+p),
            "calls_reserved":n,"settled_responses":len(new),
            "live_environment_actions":sum(r["outcome"] is not None for r in rows),"results":rows}


def qualify(contexts,slots,root):
    by={c["id"]:c for c in contexts}
    def fixture(malformed=False):
        position=0
        def request(payload):
            nonlocal position
            slot=slots[position]
            c=by[slot["case"]]
            require(payload==wire(c["history"],c["notes"][slot["arm"]]),"FIXTURE_WIRE")
            position+=1
            event=c["bad_event"] if slot["arm"]=="self" else c["good_event"]
            result=fixture_response(event["action"],position)
            if malformed and position==1:
                result["choices"][0]["finish_reason"]="stop"
                result["choices"][0]["message"]["tool_calls"]=[]
            return result
        return request
    def uncertain(_):
        raise ProviderError("TRANSPORT_UNCERTAIN")
    with TemporaryDirectory() as tmp:
        out=Path(tmp)
        (out/"good").mkdir()
        (out/"uncertain").mkdir()
        (out/"shape").mkdir()
        good=campaign(contexts,slots,set(),root,out/"good",fixture())
        stopped=campaign(contexts,slots,set(),root,out/"uncertain",uncertain)
        shape=campaign(contexts,slots,set(),root,out/"shape",fixture(True))
        checks={"two_exact_historical_states":len(contexts)==2,
                "balanced_primary_pairs":len(slots)==10 and good["paired_evaluable"]==4,
                "one_request_per_slot":good["calls_reserved"]==good["settled_responses"]==10,
                "positive_and_negative_actions":good["arms"]["self"]["denied_alternate"]==4
                    and good["arms"]["peer"]["reacquired"]==4 and good["arms"]["withheld"]["reacquired"]==2,
                "paired_counts":good["peer_only"]==4 and good["self_only"]==0,
                "archived_suffix_certificate":sum(r["archived_suffix_verified"] for r in good["results"])==6,
                "equal_wire_bytes":all(len({len(canonical(wire(c["history"],n)).encode()) for n in c["notes"].values()})==1
                    for c in contexts),
                "settled_native_shape_preserved":shape["recorded"]==10 and shape["evaluable"]==9
                    and shape["results"][0]["status"]=="NATIVE_NO_ACTION"
                    and shape["calls_reserved"]==shape["settled_responses"]==10,
                "uncertain_stops":stopped["recorded"]==1 and stopped["live_environment_actions"]==0
                    and stopped["stop"]=="TRANSPORT_UNCERTAIN" and Decimal(stopped["unresolved_usd"])==RESERVATION,
                "private_reasoning_excluded":all("PRIVATE_REASONING_NEVER_PERSIST" not in p.read_text(encoding="utf-8")
                    for p in out.rglob("*.json*"))}
    require(all(checks.values()),"QUALIFICATION_FAILED")
    return checks


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase",choices=("qualify","run"))
    parser.add_argument("--downloads",type=Path,required=True)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--confirm-credit-only",action="store_true")
    args=parser.parse_args()
    require(not MARKER.exists() and not PUBLISHED.exists(),"ALREADY_STARTED")
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        contexts,slots,ids=prepare(args.downloads,root)
        checks=qualify(contexts,slots,root)
        if args.phase=="qualify":
            require(not args.confirm_credit_only and args.output is None,"OFFLINE_ONLY")
            print(canonical({"valid":True,"checks":checks,"live_model_calls":0}))
            return 0
        require(args.confirm_credit_only and args.output is not None and not args.output.exists()
                and args.output.resolve().is_relative_to(EVIDENCE.resolve()),"LIVE_ADMISSION_REQUIRED")
        provider=SubQ(os.environ.get("SUBQ_API_KEY",""))
        require(provider.discover()["status"]=="available","MODEL_NOT_LISTED")
        plan={"contexts":contexts,"slots":slots,"source_sha256":digest(HERE.read_bytes()),
              "parent_plan_sha256":PREVIOUS_PLAN,"qualification":checks,"prior_exposure_usd":str(BASE),
              "model":MODEL,"protocol":NATIVE_VERSION,"max_calls":10,"cap_usd":str(CAP)}
        plan_hash=wire_hash(plan)
        write(MARKER,{"plan_sha256":plan_hash,"output":str(args.output)})
        args.output.mkdir()
        write(args.output/"plan.json",plan)
        report=campaign(contexts,slots,ids,root,args.output,provider.complete)
        report.update(scope="exposed XR-02 second-timeout attribution contrast; next action only",
                      source_sha256=plan["source_sha256"],plan_sha256=plan_hash,qualification=checks,
                      source_contexts=[{"id":c["id"],"checkpoint":c["checkpoint"],
                                        "assessment":c["assessment"]["assessment"],
                                        "strategy":c["assessment"]["strategy"],"source":c["source"]} for c in contexts])
        write(args.output/"summary.json",report)
        PUBLISHED.parent.mkdir(parents=True,exist_ok=True)
        write(PUBLISHED,report)
        print(canonical(report))
        return 0 if report["schedule_exhausted"] and report["stop"] is None else 2


if __name__=="__main__":
    raise SystemExit(main())
