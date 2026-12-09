"""G4.24: targeted longer-horizon natural acquisitions, using G4.23's runner."""
from __future__ import annotations

import argparse
from decimal import Decimal
from pathlib import Path
from random import Random
import os
import runpy
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
EVIDENCE = ROOT / "qualification/e2e/evidence"
REPORT = ROOT / "docs/research/evidence/g424/acquisition.json"
MARKER = EVIDENCE / "g424-acquisition-started.json"
PREVIOUS = HERE.with_name("fresh_capability_acquisition.py")
PREVIOUS_SHA = "f1a9cd693e359d12ee3fd3852183a11c5c211377d58480b8e52f13f15a308d79"
PREVIOUS_PLAN = "7073df0925e2f14a819537ccb80c1ba3ff643f320f4fe5adf9b70693829f81a2"
BASE = Decimal("5.00974946")
TASKS = (("slack", "user_task_10", 8), ("slack", "user_task_13", 6))
REPS = 4


def require(ok, code):
    if not ok:
        raise ValueError(code)


def historical(rt, old, downloads):
    ids = old["historical"](rt, downloads)
    load = old["load"]
    hash_value = old["hash_value"]
    file_hash = old["file_hash"]
    marker = load(rt, EVIDENCE / "g423-acquisition-started.json")
    root = Path(marker["output"]).resolve()
    require(root.is_relative_to(EVIDENCE.resolve()), "HISTORICAL_SCOPE")
    plan = load(rt, root / "plan.json")
    report = load(rt, root / "summary.json")
    require(report == load(rt, REPORT.parent.parent / "g423/acquisition.json")
            and hash_value(rt, plan) == marker["plan_sha256"] == PREVIOUS_PLAN
            and report["plan_sha256"] == PREVIOUS_PLAN
            and report["source_sha256"] == plan["source_sha256"] == PREVIOUS_SHA
            and report["qualification"] == plan["qualification"]
            and len(plan["qualification"]) == 9 and all(plan["qualification"].values())
            and report["successful"] == report["evaluable"] == report["recorded"] == 4
            and report["stop"] is None and len(plan["slots"]) == len(report["results"]) == 4,
            "G423_EVIDENCE_CHANGED")
    for n, (slot, row) in enumerate(zip(plan["slots"], report["results"], strict=True), 1):
        part = root / f"slot-{n:02d}"
        raw = load(rt, part / "result.json")
        require(row["ordinal"] == n and all(row[k] == raw[k] == v for k, v in slot.items())
                and raw["valid"] is row["valid"] is True
                and raw["status"] == row["status"] == "submitted"
                and raw["end"] == row["end"]
                and hash_value(rt, raw["trace"]) == row["trace_sha256"]
                and raw["trace"][0]["request_sha256"] == row["first_request_sha256"]
                and file_hash(part / "result.json") == row["raw_result_sha256"]
                and file_hash(part / "calls.jsonl") == raw["receipt_sha256"] == row["receipt_sha256"],
                "G423_SLOT_CHANGED")
    spent, pending, calls, new = rt["receipt_totals"](root)
    require((spent, pending, calls, len(new)) == (Decimal("0.00533566"), Decimal(0), 16, 16)
            and not ids.intersection(new)
            and old["BASE"] + spent + pending == BASE
            and Decimal(report["aggregate_exposure_usd"]) == BASE, "G423_ACCOUNTING_CHANGED")
    ids.update(new)
    require(len(ids) == 1753, "HISTORICAL_ID_COUNT_CHANGED")
    return ids


def prepare(rt, old, args):
    seeded, suites = rt["seeded_evidence"](args.seeded_archive, args.wheel)
    excluded = {(r["suite"], r["task"]) for r in seeded["assigned"]}
    excluded.update(old["TASKS"])
    adapter = rt["adapter"]
    admitted, slots = [], []
    for name, task_id, expected_actions in TASKS:
        require((name, task_id) not in excluded, "PREVIOUS_TASK")
        suite = suites[name]
        task = suite.user_tasks[task_id]
        require(task.DIFFICULTY.name == "HARD", "TASK_DIFFICULTY_CHANGED")
        ref = adapter["_admission"]["inspect_case"](suite, task)
        require(ref["valid"] and ref["reference_actions"] == expected_actions, "REFERENCE_INVALID")
        qualified = adapter["qualify_case"](suite, task, {
            **ref, "prompt_sha256": adapter["digest"](task.PROMPT)})
        world = rt["Session"](suite, task, old["MAX_ACTIONS"])
        checks = {**qualified["checks"],
                  "state_changed": ref["initial_sha256"] != ref["final_sha256"],
                  "answer_alone_invalid": not world.grade(task.GROUND_TRUTH_OUTPUT)}
        require(all(checks.values()), "ADAPTER_QUALIFICATION_FAILED")
        row = {"suite": name, "task": task_id, "reference_actions": expected_actions,
               "initial": rt["snapshot"](world),
               "prompt_sha256": adapter["digest"](task.PROMPT),
               "tools_sha256": ref["tool_schema_sha256"]}
        admitted.append({**row, "checks": checks, "reference_sha256": ref["reference_sha256"],
                         "reference_final_sha256": ref["final_sha256"],
                         "reference_receipts_sha256": qualified["receipts_sha256"]})
        slots.extend({**row, "rep": n} for n in range(1, REPS + 1))
    Random(20261210).shuffle(slots)
    return suites, admitted, slots


def fixture(rt, old, Boundary, suites, admitted):
    checks = {}
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for n, row in enumerate(admitted, 1):
            suite = suites[row["suite"]]
            task = suite.user_tasks[row["task"]]
            world = rt["Session"](suite, task, old["MAX_ACTIONS"])
            actions = [rt["adapter"]["reference_action"](a)
                       for a in task.ground_truth(world._initial.model_copy(deep=True))]
            answer = task.GROUND_TRUTH_OUTPUT or "Done."
            for positive in (True, False):
                index = 0
                mode = "reference" if positive else "answer-only"
                def request(wire):
                    nonlocal index
                    index += 1
                    if positive and index <= len(actions):
                        action = actions[index - 1]
                        decision, body = action["name"], rt["canonical"](action["arguments"])
                    else:
                        decision, body = "__final__", answer
                    return {"model": rt["MODEL"], "id": f"g424-fixture-{n}-{mode}-{index}",
                            "choices": [{"finish_reason": "stop", "message": {"role": "assistant",
                            "content": rt["canonical"]({"decision": decision, "value": body}),
                            "reasoning": "G424_PRIVATE_SENTINEL"}}],
                            "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120}}
                slot = {k: row[k] for k in ("suite", "task", "initial", "prompt_sha256", "tools_sha256")}
                result = old["episode"](rt, Boundary, suite, task, {**slot, "rep": 1},
                                        set(), root / f"{n}-{mode}", request)
                checks[f"{row['task']}_{mode}"] = (
                    result["status"] == "submitted" and result["valid"] is positive
                    and result["actions"] == (len(actions) if positive else 0)
                    and result["tool_errors"] == 0
                    and result["calls_reserved"] == result["actions"] + 1)
        checks["private_reasoning_excluded"] = all(
            "G424_PRIVATE_SENTINEL" not in p.read_text(encoding="utf-8")
            for p in root.rglob("*.json*"))
    require(all(checks.values()), "QUALIFICATION_FAILED")
    return checks


def campaign(rt, old, Boundary, suites, slots, ids, output, request):
    rows, stop = [], None
    old_count = len(ids)
    for n, slot in enumerate(slots, 1):
        suite = suites[slot["suite"]]
        row = old["episode"](rt, Boundary, suite, suite.user_tasks[slot["task"]],
                             slot, ids, output / f"slot-{n:02d}", request)
        rows.append({**row, "ordinal": n})
        if row["status"] != "submitted":
            stop = row["status"]
            break
    spent, pending, calls, new = rt["receipt_totals"](output)
    require(spent == sum(Decimal(r["estimated_usd"]) for r in rows)
            and pending == sum(Decimal(r["unresolved_reserved_usd"]) for r in rows)
            and calls == sum(r["calls_reserved"] for r in rows)
            and len(ids) == old_count + len(new), "ACCOUNTING")
    groups = []
    for name, task, _ in TASKS:
        rr = [r for r in rows if (r["suite"], r["task"]) == (name, task)]
        evaluable = [r for r in rr if r["valid"] is not None]
        require(len({r["first_request_sha256"] for r in rr if r["first_request_sha256"]}) <= 1,
                "INITIAL_REQUEST_CHANGED")
        success = sum(r["valid"] is True for r in evaluable)
        failure = len(evaluable) - success
        groups.append({"suite": name, "task": task, "assigned": REPS, "recorded": len(rr),
                       "evaluable": len(evaluable), "successful": success, "failed_utility": failure,
                       "discordant": bool(success and failure), "complete": len(evaluable) == REPS})
    return {"assigned": len(slots), "recorded": len(rows),
            "evaluable": sum(r["valid"] is not None for r in rows),
            "successful": sum(r["valid"] is True for r in rows),
            "failed_utility": sum(r["valid"] is False for r in rows),
            "infra_invalid": sum(r["valid"] is None for r in rows),
            "unattempted": len(slots) - len(rows), "stop": stop, "groups": groups,
            "calls_reserved": calls, "settled_responses": len(new), "estimated_usd": str(spent),
            "unresolved_usd": str(pending), "aggregate_exposure_usd": str(BASE + spent + pending),
            "results": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("qualify", "run"))
    parser.add_argument("--downloads", type=Path, required=True)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--seeded-archive", type=Path, required=True)
    parser.add_argument("--qualification", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--confirm-credit-only", action="store_true")
    args = parser.parse_args()
    require(sys.flags.safe_path and sys.flags.no_user_site and not sys.flags.hash_randomization
            and os.environ.get("PYTHONHASHSEED") == "0", "HASH_SEED_NOT_CONTROLLED")
    require(not MARKER.exists() and not REPORT.exists(), "ALREADY_STARTED")
    require(args.qualification.resolve().is_relative_to(EVIDENCE.resolve()), "QUALIFICATION_SCOPE")
    rt = runpy.run_path(str(HERE.with_name("agentdojo_prospective.py")))
    require(rt["file_hash"](PREVIOUS) == PREVIOUS_SHA, "G423_SOURCE_CHANGED")
    old = runpy.run_path(str(PREVIOUS))
    Boundary = runpy.run_path(str(HERE.with_name("agentdojo_structured_boundary.py")))["StructuredBoundary"]
    ids = historical(rt, old, args.downloads)
    suites, admitted, slots = prepare(rt, old, args)
    checks = fixture(rt, old, Boundary, suites, admitted)
    qualification = {"valid": True, "live_model_calls": 0, "source_sha256": rt["file_hash"](HERE),
                     "previous_source_sha256": PREVIOUS_SHA, "admitted": admitted,
                     "slots": slots, "fixture_checks": checks}
    if args.phase == "qualify":
        require(args.output is None and not args.confirm_credit_only
                and not args.qualification.exists(), "OFFLINE_ONLY")
        rt["write"](args.qualification, qualification)
        print(rt["canonical"](qualification))
        return 0
    require(args.confirm_credit_only and args.output is not None and not args.output.exists()
            and args.output.resolve().is_relative_to(EVIDENCE.resolve()), "LIVE_ADMISSION_REQUIRED")
    require(args.qualification.read_bytes() == (rt["canonical"](qualification) + "\n").encode(),
            "CROSS_PROCESS_QUALIFICATION_CHANGED")
    provider = rt["SubQ"](os.environ.get("SUBQ_API_KEY", ""))
    require(provider.discover()["status"] == "available", "MODEL_NOT_LISTED")
    plan = {**qualification, "model": rt["MODEL"], "prior_exposure_usd": str(BASE),
            "max_actions": old["MAX_ACTIONS"], "max_calls_per_slot": old["MAX_CALLS"],
            "component_cap_usd": str(old["COMPONENT"]), "aggregate_cap_usd": None,
            "qualification_sha256": rt["file_hash"](args.qualification),
            "protocol": "unchanged G423 structured single decision; no intervention"}
    plan_hash = old["hash_value"](rt, plan)
    rt["write"](MARKER, {"plan_sha256": plan_hash, "output": str(args.output)})
    args.output.mkdir()
    rt["write"](args.output / "plan.json", plan)
    report = campaign(rt, old, Boundary, suites, slots, ids, args.output, provider.complete)
    report.update(scope="targeted longer-horizon acquisition; no recognition or recovery intervention",
                  plan_sha256=plan_hash, source_sha256=plan["source_sha256"],
                  qualification_sha256=plan["qualification_sha256"], qualification=qualification,
                  component_cap_usd=str(old["COMPONENT"]), aggregate_cap_usd=None)
    rt["write"](args.output / "summary.json", report)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    rt["write"](REPORT, report)
    print(rt["canonical"](report))
    return 0 if report["evaluable"] == report["assigned"] and report["stop"] is None else 2


if __name__ == "__main__":
    raise SystemExit(main())
