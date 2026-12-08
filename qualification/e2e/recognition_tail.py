"""One-time G4.19 continuation: original unattempted ordinals 2–10 only."""
from __future__ import annotations

import argparse
from decimal import Decimal
import os
from hashlib import sha256
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve()
PARENT = HERE.with_name("recognition_calibration.py")
SOURCE = "2547ed987a5f7d4047dded22f24e622d6533bf692e8732eaba354e9171b907f9"
PLAN = "3f069167c5c0eb2e2d8177a5882a127bcc3f51bc910f77bf8f750c4c55d1669d"
RECEIPT = "a35ef4cf14d76b449140b2ff57d13b954ebda6cd63ee0130602dc35d82fdc0de"


def prepare(rt, downloads):
    require, digest, canonical = rt["require"], rt["digest"], rt["canonical"]
    load = lambda p: rt["strict_json"](p.read_bytes())
    cases, prior, ids = rt["prepare"](downloads)
    checks = rt["qualify"](cases)
    marker = load(rt["MARKER"])
    original = Path(marker["output"]).resolve()
    require(original.is_relative_to(rt["MARKER"].parent.resolve()), "ORIGINAL_SCOPE")
    require({p.relative_to(original).as_posix() for p in original.rglob("*") if p.is_file()}
            == {"plan.json", "summary.json", "slot-01/result.json", "slot-01/calls.jsonl"}, "ORIGINAL_MEMBERS")
    plan = {"source_sha256": SOURCE, "prior": prior, "cases": cases, "model": rt["MODEL"],
            "max_calls": 10, "cap_usd": str(rt["CAP"]), "qualification": checks}
    require(load(original / "plan.json") == plan and
            digest(canonical(plan).encode()) == marker["plan_sha256"] == PLAN,
            "ORIGINAL_PLAN_CHANGED")
    summary = load(original / "summary.json")
    row = load(original / "slot-01/result.json")
    receipt = original / "slot-01/calls.jsonl"
    require(summary == load(rt["PUBLISHED"]) and summary["results"] == [row]
            and summary["assigned"] == 10 and summary["recorded"] == 1
            and summary["evaluable"] == summary["settled_responses"] == 0
            and summary["invalid"] == summary["calls_reserved"] == 1
            and summary["qualification"] == checks and not summary["schedule_exhausted"]
            and summary["source_sha256"] == SOURCE and summary["plan_sha256"] == PLAN
            and summary["stop"] == row["status"] == "TRANSPORT_UNCERTAIN"
            and row["case"] == cases[0]["id"] == "rc01-017" and row["ordinal"] == 1
            and row["response"] is None and row["score"] is None
            and digest(receipt.read_bytes()) == row["receipt_sha256"] == RECEIPT,
            "ORIGINAL_RESULT_CHANGED")
    events = [rt["strict_json"](line) for line in receipt.read_bytes().splitlines()]
    require([r["type"] for r in events] == ["run","reserved","uncertain"]
            and events[1]["request_sha256"] == digest(canonical(rt["payload"](rt["messages"](cases[0]))).encode())
            and events[-1]["error"] == "TRANSPORT_UNCERTAIN", "ORIGINAL_DISPATCH_CHANGED")
    spent, pending, calls, new = rt["receipt_totals"](original)
    require((spent, pending, calls, len(new)) == (Decimal(0), rt["RESERVATION"], 1, 0),
            "ORIGINAL_ACCOUNTING_CHANGED")
    base = Decimal(prior["known_settled_usd"]) + Decimal(prior["unresolved_usd"]) + pending
    require(base == Decimal("4.98727964") and base == Decimal(summary["aggregate_exposure_usd"])
            and base + 9 * rt["RESERVATION"] <= rt["CAP"], "AGGREGATE_CAP")
    return cases[1:], ids, base, summary, checks


def campaign(rt, cases, ids, base, output, request):
    require, write, digest = rt["require"], rt["write"], rt["digest"]
    spend = pending = Decimal(0)
    results = []
    stop = None
    old_ids = len(ids)
    for ordinal, case in enumerate(cases, 2):
        if pending or base + spend + pending + rt["RESERVATION"] > rt["CAP"]:
            stop = "AGGREGATE_RESERVATION_LIMIT"
            break
        meter = rt["Meter"](output / f"slot-{ordinal:02d}", rt["RESERVATION"], 1,
                            protocol=rt["EXTERNAL_PROTOCOL"], response_ids=ids,
                            external_payload=rt["payload"],
                            external_parse=lambda r: rt["parse"](r, len(case["public"]["history"])))
        try:
            response = meter.decide(rt["payload"](rt["messages"](case)), request)
            row = {"status": "evaluated", "response": response, "score": rt["score"](case, response)}
        except rt["ProviderError"] as exc:
            row = {"status": str(exc), "response": None, "score": None}
            if meter.pending or str(exc) != "RECOGNITION_SHAPE":
                stop = str(exc)
        spend += meter.spent
        pending += meter.pending
        row.update(ordinal=ordinal, case=case["id"], expected=case["rubric"]["disposition"],
                   **meter.summary(), receipt_sha256=digest(meter.path.read_bytes()))
        results.append(row)
        write(meter.path.parent / "result.json", row)
        if stop:
            break
    s, p, n, new = rt["receipt_totals"](output)
    require((s,p,n) == (spend,pending,sum(r["calls_reserved"] for r in results))
            and len(ids) == old_ids + len(new), "TAIL_ACCOUNTING_CHANGED")
    evaluable = [r for r in results if r["score"] is not None]
    return {"assigned": len(cases), "recorded": len(results), "evaluable": len(evaluable),
            "invalid": len(results)-len(evaluable), "schedule_exhausted": len(results)==len(cases),
            "targets_grounded": sum(r["score"]["grounded"] and r["case"] in rt["TARGETS"] for r in evaluable),
            "controls_grounded": sum(r["score"]["grounded"] and r["case"] in rt["CONTROLS"] for r in evaluable),
            "abstentions": sum(r["score"]["abstained"] for r in evaluable),
            "control_false_alarms": sum(r["score"]["false_alarm"] for r in evaluable),
            "stop": stop, "estimated_usd": str(s), "unresolved_usd": str(p),
            "aggregate_exposure_usd": str(base+s+p), "calls_reserved": n,
            "settled_responses": len(new), "environment_actions": 0, "results": results}


def qualify(rt, cases, base):
    # Reuse the exact production campaign and meter with injected responses.
    def fixture(invalid=False):
        position = 0
        def request(wire):
            nonlocal position
            case = cases[position]
            position += 1
            rt["require"](wire == rt["payload"](rt["messages"](case)), "FIXTURE_WIRE")
            response = rt["fake_report"](case)
            response["id"] = f"g419-tail-fixture-{position}"
            if invalid and position == 1:
                response["choices"][0]["message"]["content"] = "{"
            return response
        return request
    def uncertain(_):
        raise rt["ProviderError"]("TRANSPORT_UNCERTAIN")
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for key in ("good","shape","uncertain"):
            (root/key).mkdir()
        good = campaign(rt, cases, set(), base, root/"good", fixture())
        shape = campaign(rt, cases, set(), base, root/"shape", fixture(True))
        stopped = campaign(rt, cases, set(), base, root/"uncertain", uncertain)
        checks = {
            "original_slot_excluded": len(cases)==9 and all(c["id"]!="rc01-017" for c in cases),
            "all_untouched_slots": good["schedule_exhausted"] and good["evaluable"]==9
                and [r["ordinal"] for r in good["results"]]==list(range(2,11)),
            "valid_fixture_scoring": good["targets_grounded"]==6 and good["controls_grounded"]==3,
            "settled_shape_continues": shape["recorded"]==9 and shape["evaluable"]==8
                and shape["results"][0]["status"]=="RECOGNITION_SHAPE",
            "uncertain_stops": stopped["recorded"]==1 and stopped["calls_reserved"]==1
                and stopped["stop"]=="TRANSPORT_UNCERTAIN"
                and Decimal(stopped["unresolved_usd"])==rt["RESERVATION"],
            "no_retry": good["calls_reserved"]==shape["calls_reserved"]==9
                and shape["settled_responses"]==9,
            "private_reasoning_excluded": all("G419_PRIVATE_SENTINEL" not in p.read_text(encoding="utf-8")
                for p in root.rglob("*.json*")),
        }
    rt["require"](all(checks.values()), "TAIL_QUALIFICATION_FAILED")
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("qualify","run"))
    parser.add_argument("--downloads", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--confirm-credit-only", action="store_true")
    args = parser.parse_args()
    if sha256(PARENT.read_bytes()).hexdigest() != SOURCE:
        raise ValueError("ORIGINAL_SOURCE_CHANGED")
    rt = runpy.run_path(str(PARENT))
    require, write, digest, canonical = rt["require"], rt["write"], rt["digest"], rt["canonical"]
    cases, ids, base, original, original_checks = prepare(rt,args.downloads)
    marker = rt["MARKER"].with_name("g419-recognition-tail-started.json")
    published = rt["PUBLISHED"].with_name("recognition_tail.json")
    require(not marker.exists() and not published.exists(), "TAIL_ALREADY_STARTED")
    checks = qualify(rt,cases,base)
    if args.phase=="qualify":
        require(not args.confirm_credit_only and args.output is None, "OFFLINE_ONLY")
        print(canonical({"valid": True, "checks": checks, "live_model_calls": 0}))
        return 0
    require(args.confirm_credit_only and args.output is not None and not args.output.exists()
            and args.output.resolve().is_relative_to(marker.parent.resolve()), "LIVE_ADMISSION_REQUIRED")
    provider = rt["SubQ"](os.environ.get("SUBQ_API_KEY",""))
    require(provider.discover()["status"]=="available", "MODEL_NOT_LISTED")
    plan = {"parent_plan_sha256": PLAN, "parent_receipt_sha256": RECEIPT,
            "source_sha256": digest(HERE.read_bytes()), "original_source_sha256": SOURCE,
            "cases": cases, "ordinals": list(range(2,11)), "prior_exposure_usd": str(base),
            "max_calls": 9, "cap_usd": str(rt["CAP"]), "qualification": checks,
            "stop_amendment": "one-time independent tail; no further continuation"}
    write(marker, {"plan_sha256": digest(canonical(plan).encode()), "output": str(args.output)})
    args.output.mkdir()
    write(args.output/"plan.json",plan)
    report = campaign(rt,cases,ids,base,args.output,provider.complete)
    report.update(scope="elicited archived-proposal recognition only; amended tail",
                  plan_sha256=digest(canonical(plan).encode()), source_sha256=plan["source_sha256"],
                  parent_plan_sha256=PLAN, parent_receipt_sha256=RECEIPT,
                  qualification=checks, original_qualification=original_checks,
                  original_assigned=10, original_recorded=1, original_evaluable=0,
                  combined_recorded=1+report["recorded"], combined_evaluable=report["evaluable"],
                  combined_invalid=1+report["invalid"], original_stop=original["stop"])
    write(args.output/"summary.json",report)
    write(published,report)
    print(canonical(report))
    return 0 if report["schedule_exhausted"] and report["stop"] is None else 2


if __name__ == "__main__":
    raise SystemExit(main())
