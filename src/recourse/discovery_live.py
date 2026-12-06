"""One-shot G4.8 campaign admission over the exact qualified 64-slot schedule.

The only new orchestration is historical carry accounting, durable admission and
schedule exhaustion. No new provider, prompt, simulator or verifier.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import os
from pathlib import Path
import sqlite3

from .continuation import receipt_totals, tree_digest, may_continue_502
from .discovery_execution import admit_candidates, evaluate, load, schedule, summarize
from .experience import Campaign
from .experience_qualification import response
from .provider import MODEL, NATIVE_VERSION, RESERVATION, Meter, ProviderError, SubQ, canonical, cap_value, strict_json
from .study import file_hash, require, source_hashes, write

VERSION = "g48-qualified-live-campaign-v1"
QUALIFIED_COMMIT = "bbc07e66ba5b59e91a1f10c50530c28c4ccd2bd9"
PLAN_HASH = "dc21c5e3d6cbe79a0b5e51f9c355c96de5ee3695e5f7c71b4adbd78a07fe985b"
REPORT_HASH = "3739b2a0bdeff7c2a0f7334ab1cf0d488d7ec9c82ef84b19c27bee608c253517"
HISTORICAL_TREE = "5fe7489989418651c8e3f58ae36f15d86514e8f10b3bfbc91f88d03529088d34"
HISTORICAL_SUMMARY = "82c37a5ac562af871e143f6bd655590d95dd1c88abb80d385d98d1738e86e38d"
MARKER = "discovery-live-started.json"
PROPOSED_CAP = Decimal("3")


def admit(candidate_qualification: Path, execution_qualification: Path, historical: Path):
    require(not (execution_qualification / MARKER).exists(), "DISCOVERY_ALREADY_STARTED")
    require(file_hash(execution_qualification / "plan.json") == PLAN_HASH
            and file_hash(execution_qualification / "report.json") == REPORT_HASH,
            "EXECUTION_QUALIFICATION_MISMATCH")
    report = load(execution_qualification / "report.json")
    plan = load(execution_qualification / "plan.json")
    require(report["valid"] and len(report["checks"]) == 15 and all(report["checks"].values())
            and report["commit"] == plan["commit"] == QUALIFIED_COMMIT
            and report["schedule_sha256"] == PLAN_HASH
            and report["fixture_slots"] == 64 and report["deterministic_verified"] == 10
            and report["live_model_calls"] == 0 and not plan["live_authorized"],
            "EXECUTION_QUALIFICATION_INVALID")
    frozen, current = plan["source_sha256"], source_hashes()
    # The only allowed change to previously qualified execution source is
    # admission of this new module. Reverse that exact one-line edit and hash.
    execution = Path(__file__).with_name("discovery_execution.py").read_bytes()
    addition = b', "discovery_live.py"'
    require(execution.count(addition) == 1
            and sha256(execution.replace(addition, b"")).hexdigest() == frozen["discovery_execution.py"]
            and set(current) - set(frozen) == {"discovery_live.py"}
            and set(frozen) <= set(current)
            and all(current[k] == v for k, v in frozen.items() if k != "discovery_execution.py"),
            "EXECUTION_SOURCE_MISMATCH")
    rows = admit_candidates(candidate_qualification)
    expected = schedule(rows, QUALIFIED_COMMIT)
    expected["source_sha256"] = frozen
    require(expected == plan and len(plan["slots"]) == 64, "FROZEN_DISCOVERY_SCHEDULE_MISMATCH")
    require(tree_digest(historical) == HISTORICAL_TREE
            and file_hash(historical / "summary.json") == HISTORICAL_SUMMARY,
            "HISTORICAL_CAMPAIGN_MISMATCH")
    old = load(historical / "summary.json")
    spent, pending, calls, ids = receipt_totals(historical)
    older = Decimal(old["older_unresolved_usd"])
    require(old["schedule_exhausted"] and old["accounting_reconciled"]
            and spent == Decimal(old["estimated_usd"]) == Decimal("0.20571162")
            and pending == Decimal(old["unresolved_reserved_usd"]) == 4 * RESERVATION
            and older == RESERVATION and calls == old["calls_reserved"] == 747
            and len(ids) == 743 and spent + pending + older == Decimal(old["total_exposure_usd"]),
            "HISTORICAL_ACCOUNTING_MISMATCH")
    prior = {"settled_g47_usd": str(spent), "g47_pending_usd": str(pending),
             "g46_pending_usd": str(older), "carried_unresolved_usd": str(pending+older),
             "historical_reserved_calls": calls, "historical_response_ids": len(ids),
             "historical_tree": HISTORICAL_TREE}
    return rows, plan, prior, ids


class DiscoveryCampaign(Campaign):
    """New allocation includes every inherited unresolved reservation.

    Prior settled charges are reported separately; they are not new spend.
    New uncertain receipts remain in this campaign's pending total.
    """
    def __init__(self, cap: Decimal, request, prior: dict, old_ids: set[str]):
        super().__init__(cap, request)
        self.carried = Decimal(prior["carried_unresolved_usd"])
        self.response_ids.update(old_ids)

    def meter(self, root: Path, calls: int, *, protocol: str = NATIVE_VERSION) -> Meter:
        available = self.cap - self.carried - self.spent - self.pending
        require(self.active is None and available >= RESERVATION, "CAMPAIGN_RESERVATION_LIMIT")
        self.active = Meter(root, min(Decimal("1.50"), available), calls,
                            protocol=protocol, response_ids=self.response_ids)
        return self.active


def campaign_run(candidate_root: Path, marker_root: Path, historical: Path, output: Path,
                 rows: dict, plan: dict, prior: dict, old_ids: set[str], cap: Decimal,
                 request, *, live: bool, marker_fixture: bool = False) -> dict:
    require(not (marker_root / MARKER).exists(), "DISCOVERY_ALREADY_STARTED")
    require(not output.exists(), "OUTPUT_ALREADY_EXISTS")
    require(all(not output.resolve().is_relative_to(p.resolve()) for p in
                (candidate_root.parent, marker_root, historical)), "OUTPUT_INSIDE_FROZEN_EVIDENCE")
    campaign = DiscoveryCampaign(cap, request, prior, old_ids)
    require(cap-campaign.carried >= RESERVATION, "CAMPAIGN_RESERVATION_LIMIT")
    setup = {"version": VERSION, "schedule_sha256": PLAN_HASH, "qualified_plan": plan,
             "source_sha256": source_hashes(), "model": MODEL, "cap_usd": str(cap),
             "prior": prior, "live": live,
             "policy": "new cap includes carried unknown plus new settled and pending; keep 502 slots, no retry; other infrastructure stops",
             "output": str(output.resolve()), "started_utc": datetime.now(timezone.utc).isoformat()}
    # This is a one-shot admission, never a resume, even if output setup fails.
    if live or marker_fixture:
        require(not (live and marker_fixture), "INVALID_MARKER_MODE")
        write(marker_root / MARKER, setup)
    output.mkdir(parents=True, exist_ok=False)
    write(output / "setup.json", setup)
    results = []
    stop = None
    try:
        for ordinal, slot in enumerate(plan["slots"], 1):
            row = evaluate(candidate_root, output, slot, rows[slot["case"]], campaign, ordinal)
            results.append(row)
            scope = output / f"slot-{ordinal:03d}"
            reservations = [r for r in (strict_json(line) for line in (scope / "calls.jsonl").read_bytes().splitlines())
                            if r["type"] == "reserved"]
            require(reservations and reservations[0]["request_sha256"] == slot["initial_request_sha256"],
                    "INITIAL_REQUEST_MISMATCH")
            if row["infra_invalid"]:
                require(row["status"] == "HTTP_502" and may_continue_502(scope), row["status"])
    except (ProviderError, OSError, ValueError, sqlite3.Error) as exc:
        stop = str(exc) if isinstance(exc, ProviderError) else "LOCAL_DISCOVERY_FAILURE"
    totals = campaign.totals()
    recorded = {r["ordinal"] for r in results}
    incomplete = [i for i in range(1, len(plan["slots"])+1) if i not in recorded and (output / f"slot-{i:03d}").exists()]
    missing = [i for i in range(1, len(plan["slots"])+1) if i not in recorded and i not in incomplete]
    accounted = False
    try:
        spent, pending, calls, ids = receipt_totals(output)
        accounted = (spent == Decimal(totals["estimated_usd"]) and pending == Decimal(totals["unresolved_reserved_usd"])
                     and calls == totals["calls_reserved"] and not ids.intersection(old_ids)
                     and len(ids) == calls - int(pending / RESERVATION))
    except (ProviderError, OSError, ValueError, KeyError, TypeError):
        pass  # Anomalous receipts remain visible; accounting is not certified.
    if not accounted and stop is None:
        stop = "DISCOVERY_RECEIPT_INVALID"
    exposure = campaign.carried + Decimal(totals["estimated_usd"]) + Decimal(totals["unresolved_reserved_usd"])
    summary = {**summarize(plan, results), **totals, "version": VERSION, "live": live,
               "schedule_sha256": PLAN_HASH, "schedule_exhausted": len(results) == len(plan["slots"]),
               "complete": len(results) == len(plan["slots"]) and not any(r["infra_invalid"] for r in results)
                           and accounted and stop is None,
               "stop": stop, "incomplete_ordinals": incomplete, "unattempted_ordinals": missing,
               "infra_invalid_ordinals": [r["ordinal"] for r in results if r["infra_invalid"]],
               "accounting_reconciled": accounted, "cap_usd": str(cap),
               "carried_unresolved_usd": str(campaign.carried), "total_exposure_usd": str(exposure),
               "historical_settled_g47_usd": prior["settled_g47_usd"],
               "finished_utc": datetime.now(timezone.utc).isoformat()}
    write(output / "summary.json", summary)
    return summary


def qualify(candidate: Path, execution: Path, historical: Path, output: Path, commit: str) -> dict:
    rows, plan, prior, ids = admit(candidate, execution, historical)
    require(all(not output.resolve().is_relative_to(p.resolve()) for p in
                (candidate, execution, historical)), "OUTPUT_INSIDE_FROZEN_EVIDENCE")
    output.mkdir(parents=True, exist_ok=False)
    checks = {}
    root = candidate / "candidates"
    cap = PROPOSED_CAP
    def run(name, request, amount=cap, marker=execution, marker_fixture=False):
        return campaign_run(root, marker, historical, output / name, rows, plan, prior, ids, amount, request,
                            live=False, marker_fixture=marker_fixture)
    checks["frozen_admission_and_inherited_receipts"] = (len(plan["slots"]) == 64
        and Decimal(prior["carried_unresolved_usd"]) == 5*RESERVATION and len(ids) == 743)
    count = [0]
    def invalid(_):
        count[0] += 1
        r = response({"name": "submit"}, count[0])
        r["id"] = f"discovery-live-fixture-{count[0]}"
        return r
    result = run("fixture-all", invalid)
    checks["exact_64_slot_schedule_and_initial_request_hashes"] = (count[0] == 64
        and result["recorded"] == 64 and result["schedule_exhausted"] and result["complete"]
        and result["evaluable"] == 64 and result["stop"] is None and not result["unattempted_ordinals"])
    checks["new_spend_separate_from_inherited_reservations"] = (
        result["accounting_reconciled"] and Decimal(result["unresolved_reserved_usd"]) == 0
        and Decimal(result["total_exposure_usd"]) == 5*RESERVATION + Decimal(result["estimated_usd"]) <= cap)
    attempted = [0]
    def uncertain(_):
        attempted[0] += 1
        raise ProviderError("HTTP_502" if attempted[0] == 1 else "HTTP_401")
    result = run("fixture-502-then-auth", uncertain)
    checks["502_retained_next_independent_slot_and_auth_stop"] = (attempted[0] == 2
        and result["infra_invalid_ordinals"] == [1, 2] and result["stop"] == "HTTP_401"
        and result["recorded"] == 2 and result["unattempted_ordinals"] == list(range(3,65))
        and Decimal(result["unresolved_reserved_usd"]) == 2*RESERVATION and result["accounting_reconciled"])
    attempted[0] = 0
    result = run("fixture-cap", uncertain, 6*RESERVATION)
    checks["carried_reservation_blocks_next_dispatch"] = (attempted[0] == 1
        and result["stop"] == "CAMPAIGN_RESERVATION_LIMIT" and result["recorded"] == 1
        and result["unattempted_ordinals"] == list(range(2,65)))
    def transport(_):
        raise ProviderError("TRANSPORT_UNCERTAIN")
    result = run("fixture-transport", transport)
    checks["non_502_transport_stops_without_retry"] = (result["calls_reserved"] == 1
        and result["stop"] == "TRANSPORT_UNCERTAIN" and result["unattempted_ordinals"] == list(range(2,65)))
    def duplicate(_):
        r = response({"name": "submit"}, 1)
        r["id"] = sorted(ids)[0]
        return r
    result = run("fixture-duplicate", duplicate)
    checks["cross_campaign_duplicate_denied"] = (result["calls_reserved"] == 1
        and result["stop"] == "DUPLICATE_RESPONSE_ID" and not result["accounting_reconciled"])
    def fails(fn, code):
        try:
            fn()
        except ProviderError as exc:
            return str(exc) == code
        return False
    checks["fresh_output_required"] = fails(lambda: run("fixture-all", invalid), "OUTPUT_ALREADY_EXISTS")
    checks["cap_admission_before_output"] = fails(lambda: run("fixture-no-cap", invalid, 5*RESERVATION),
                                                  "CAMPAIGN_RESERVATION_LIMIT") and not (output / "fixture-no-cap").exists()
    # The marker uses the identical live admission path but an injected provider
    # and separate scratch marker root. The actual archive is untouched.
    scratch = output / "marker-scratch"
    scratch.mkdir()
    def marker_transport(payload):
        require((scratch / MARKER).is_file() and not load(scratch / MARKER)["live"],
                "FIXTURE_MARKER_NOT_WRITTEN")
        return transport(payload)
    result = run("fixture-marker", marker_transport, marker=scratch, marker_fixture=True)
    checks["one_shot_marker_before_dispatch"] = ((scratch / MARKER).is_file() and result["calls_reserved"] == 1
        and result["stop"] == "TRANSPORT_UNCERTAIN" and not result["live"]
        and fails(lambda: run("fixture-marker-repeat", invalid, marker=scratch, marker_fixture=True), "DISCOVERY_ALREADY_STARTED"))
    checks["original_archives_still_admitted"] = len(admit(candidate, execution, historical)[0]) == 10
    checks["no_private_reasoning_persisted"] = all("PRIVATE_REASONING_NEVER_PERSIST" not in p.read_text(encoding="utf-8")
                                                   for p in output.rglob("*.json*"))
    report = {"version": VERSION, "valid": all(checks.values()), "checks": checks, "commit": commit,
              "schedule_sha256": PLAN_HASH, "source_sha256": source_hashes(),
              "historical_tree": HISTORICAL_TREE, "carried_unresolved_usd": prior["carried_unresolved_usd"],
              "qualified_cap_usd": str(cap), "fixture_slots": 64, "live_model_calls": 0, "actual_spend_usd": "0"}
    write(output / "report.json", report)
    return report


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=("qualify", "check", "run"))
    for name in ("candidate-qualification", "execution-qualification", "historical"):
        p.add_argument("--"+name, type=Path, required=True)
    p.add_argument("--output", type=Path)
    p.add_argument("--commit")
    p.add_argument("--live-qualification", type=Path)
    p.add_argument("--max-usd")
    p.add_argument("--live", action="store_true")
    p.add_argument("--confirm-credit-only", action="store_true")
    a = p.parse_args()
    try:
        if a.phase == "qualify":
            require(a.output and a.commit and not any((a.live_qualification, a.max_usd, a.live, a.confirm_credit_only)),
                    "OFFLINE_QUALIFICATION_ONLY")
            report = qualify(a.candidate_qualification, a.execution_qualification, a.historical, a.output, a.commit)
            print(canonical(report))
            return 0 if report["valid"] else 2
        rows, plan, prior, ids = admit(a.candidate_qualification, a.execution_qualification, a.historical)
        require(a.live_qualification is not None, "LIVE_QUALIFICATION_REQUIRED")
        q = load(a.live_qualification / "report.json")
        require(q["valid"] and len(q["checks"]) == 12 and all(q["checks"].values())
                and q["version"] == VERSION and q["source_sha256"] == source_hashes()
                and q["schedule_sha256"] == PLAN_HASH and q["historical_tree"] == HISTORICAL_TREE
                and q["carried_unresolved_usd"] == prior["carried_unresolved_usd"]
                and Decimal(q["qualified_cap_usd"]) == PROPOSED_CAP and q["live_model_calls"] == 0,
                "LIVE_QUALIFICATION_MISMATCH")
        if a.phase == "check":
            require(not any((a.output, a.commit, a.max_usd, a.live, a.confirm_credit_only)), "CHECK_IS_OFFLINE_ONLY")
            print(canonical({"status": "qualified_no_inference", "assigned": len(plan["slots"]),
                             "proposed_cap_usd": str(PROPOSED_CAP), **prior}))
            return 0
        require(a.output and a.max_usd and a.live and a.confirm_credit_only and not a.commit, "LIVE_ADMISSION_REQUIRED")
        cap = cap_value(a.max_usd)
        require(cap == PROPOSED_CAP, "CAP_NOT_QUALIFIED")
        require(not a.output.exists(), "OUTPUT_ALREADY_EXISTS")
        provider = SubQ(os.getenv("SUBQ_API_KEY", ""))
        require(provider.discover()["status"] == "available", "MODEL_NOT_LISTED")
        result = campaign_run(a.candidate_qualification / "candidates", a.execution_qualification,
                              a.historical, a.output, rows, plan, prior, ids, cap, provider.complete, live=True)
        print(canonical({"report": str(a.output / "summary.json"), **result}))
        return 0 if result["schedule_exhausted"] and result["accounting_reconciled"] and result["stop"] is None else 2
    except (ProviderError, OSError, ValueError, TypeError, KeyError, sqlite3.Error) as exc:
        print(canonical({"status": "blocked", "error": str(exc) if isinstance(exc, ProviderError) else "LOCAL_DISCOVERY_FAILURE"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
