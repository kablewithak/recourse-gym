"""One-shot completion of the five unattempted G4.7 holdout slots."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal
import os
from pathlib import Path
import shutil
import sqlite3

from .continuation import (CAMPAIGN_TREE, PLAN_TREE, ORIGINAL_COMMIT, QUALIFICATION_HASH,
                           CarryCampaign, load, may_continue_502, receipt_totals, tree_digest)
from .provider import RESERVATION, ProviderError, SubQ, canonical, cap_value
from .replication import evaluate_holdout, summarize
from .reward import score
from .study import file_hash, require, source_hashes, write
from .trusted import read, snapshot_digest, verify

VERSION = "g47-reviewed-holdout-closeout-v1"
MARKER = "holdout-closeout-started.json"
STARTED_PLAN_TREE = "7568adad5a36cd08a9144714dcbdf4f653a36c0df800d87e8a1d94681f9a46ce"
LATEST_TREE = "527cd4ace1e15696ad0294978cde30968091ede822a540b5858786e78cc7053f"
CONTINUATION_REPORT = "bf0deaf631840d5c2ad9da5c3946776ae34299b5aa427ecc11aebed78a999e4e"
NEW_FILES = {"holdout_closeout.py", "holdout_closeout_qualification.py"}
HOLDOUT_FIELDS = ("case", "repetition", "valid", "status", "infra_invalid",
                  "grade", "actions", "estimated_usd")


def holdout_view(row: dict) -> dict:
    return {k: row[k] for k in HOLDOUT_FIELDS}


def validate_result(root: Path, item: dict, ordinal: int, checkpoint: Path | None = None,
                    reference_cost: int | None = None) -> dict:
    row = load(root / "result.json")
    require(row["ordinal"] == ordinal and all(row[k] == v for k, v in item.items()),
            "RESULT_ORDER_MISMATCH")
    db = root / "episode.sqlite3"
    v = verify(db)
    require(v == row["verification"] and v["valid"] == row["valid"], "RESULT_VERIFIER_MISMATCH")
    if checkpoint is None:
        grade = score(db)
    else:
        before, after = read(checkpoint)[1], read(db)[1]
        require(after[:len(before)] == before and snapshot_digest(checkpoint) == row["checkpoint_digest"],
                "RESULT_CHECKPOINT_MISMATCH")
        grade = score(db, checkpoint=checkpoint, reference_cost=reference_cost)
    require(grade == row["grade"] and file_hash(root / "calls.jsonl") == row["calls_sha256"],
            "RESULT_GRADE_OR_RECEIPT_MISMATCH")
    spent, pending, calls, _ = receipt_totals(root)
    require(spent == Decimal(row["estimated_usd"]) and pending == Decimal(row["unresolved_reserved_usd"])
            and calls == row["calls_reserved"], "RESULT_ACCOUNTING_MISMATCH")
    return row


def preserved(original: Path, latest: Path, *, renamed_summary: str) -> bool:
    return all(file_hash(p) == file_hash(latest / (renamed_summary if p.relative_to(original).as_posix() == "summary.json"
                                                   else p.relative_to(original)))
               for p in original.rglob("*") if p.is_file())


def validate_holdout(plan_root: Path, original: Path, latest: Path,
                     original_qualification: Path, continuation_qualification: Path) -> tuple[dict, dict, list[dict]]:
    require(not (plan_root / MARKER).exists(), "HOLDOUT_CLOSEOUT_ALREADY_STARTED")
    require(tree_digest(plan_root) == STARTED_PLAN_TREE and tree_digest(original) == CAMPAIGN_TREE
            and tree_digest(latest) == LATEST_TREE, "REVIEWED_ARCHIVE_MISMATCH")
    require(file_hash(original_qualification / "report.json") == QUALIFICATION_HASH
            and file_hash(continuation_qualification / "report.json") == CONTINUATION_REPORT,
            "QUALIFICATION_RECEIPT_MISMATCH")
    require(preserved(original, latest, renamed_summary="original-summary.json"),
            "ORIGINAL_COPY_MISMATCH")
    plan = load(plan_root / "plan.json")
    setup = load(latest / "setup.json")
    prior = load(latest / "continuation-setup.json")
    summary = load(latest / "summary.json")
    marker = load(plan_root / "continuation-started.json")
    require(plan["commit"] == ORIGINAL_COMMIT and setup["plan"] == plan
            and setup["plan_sha256"] == file_hash(plan_root / "plan.json")
            and marker["plan_tree"] == prior["plan_tree"] == PLAN_TREE
            and marker["original_tree"] == prior["original_tree"] == CAMPAIGN_TREE,
            "PLAN_BINDING_MISMATCH")
    frozen = prior["source_sha256"]
    current = source_hashes()
    require(all(current.get(k) == v for k, v in frozen.items())
            and set(current) - set(frozen) == NEW_FILES
            and all(frozen.get(k) == v for k, v in plan["source_sha256"].items()),
            "FROZEN_SOURCE_MISMATCH")
    for variant in plan["variants"]:
        c = variant["case"]
        ref = plan_root / f"{c}-reference.sqlite3"
        require(snapshot_digest(plan_root / f"{c}.sqlite3") == variant["genesis_digest"]
                and snapshot_digest(ref) == variant["reference_digest"] and verify(ref)["valid"],
                "FROZEN_WORLD_MISMATCH")
    acquired = []
    for item in plan["acquisition_order"]:
        root = latest / item["id"]
        a = load(root / "acquisition.json")
        require(all(a[k] == v for k, v in item.items())
                and snapshot_digest(root / "prefix" / "episode.sqlite3") == a["prefix_digest"],
                "ACQUISITION_MISMATCH")
        if a["eligible"]:
            checkpoint = root / "post" / "episode.sqlite3"
            witness = root / "witness.sqlite3"
            before, after = read(checkpoint)[1], read(witness)[1]
            require(snapshot_digest(checkpoint) == a["checkpoint_digest"]
                    and snapshot_digest(witness) == a["witness_digest"] and verify(witness)["valid"]
                    and after[:len(before)] == before
                    and score(witness, checkpoint=checkpoint, reference_cost=a["reference_cost"]) == a["witness_grade"],
                    "WITNESS_MISMATCH")
        acquired.append(a)
    eligible = {a["id"]: a for a in acquired if a["eligible"]}
    order = [t for t in plan["evaluation_order"] if t["id"] in eligible]
    manifest = load(latest / "evaluation-manifest.json")
    require(manifest["order"] == order and manifest["acquisitions"] ==
            [{"id": a["id"], "eligible": a["eligible"],
              "sha256": file_hash(latest / a["id"] / "acquisition.json")} for a in acquired],
            "EVALUATION_MANIFEST_MISMATCH")
    trials = [validate_result(latest / f"trial-{i:03d}", item, i,
                              latest / item["id"] / "post" / "episode.sqlite3",
                              eligible[item["id"]]["reference_cost"])
              for i, item in enumerate(order, 1)]
    pairs, per = summarize(acquired, trials)
    require(len(acquired) == 12 and len(eligible) == 8 and len(trials) == 48 and len(pairs) == 22
            and pairs == summary["pairs"] and per == summary["per_acquisition"]
            and [r["ordinal"] for r in trials if r["infra_invalid"]] == [8, 10],
            "MATCHED_LEDGER_MISMATCH")
    count = summary["holdout_recorded"]
    require(count == 13 and len(plan["holdout_order"]) == 18 and summary["stop"] == "HOLDOUT_INFRA_STOP"
            and not summary["schedule_exhausted"] and not summary["complete"], "HOLDOUT_STOP_MISMATCH")
    old = [validate_result(latest / f"holdout-{i:02d}", item, i)
           for i, item in enumerate(plan["holdout_order"][:count], 1)]
    require([holdout_view(r) for r in old] == summary["holdout"]
            and [r["ordinal"] for r in old if r["infra_invalid"]] == [13]
            and old[-1]["status"] == "TRANSPORT_UNCERTAIN"
            and sum(r["valid"] and not r["infra_invalid"] for r in old) == 5
            and all(not (latest / f"holdout-{i:02d}").exists() for i in range(count+1, 19)),
            "HOLDOUT_LEDGER_MISMATCH")
    spent, pending, calls, ids = receipt_totals(latest)
    older = Decimal(setup["prior_charge"]["carried_unresolved_reservation_usd"])
    require(spent == Decimal(summary["estimated_usd"]) == Decimal("0.18170138")
            and pending == Decimal(summary["unresolved_reserved_usd"]) == 4 * RESERVATION
            and calls == summary["calls_reserved"] == 676 and len(ids) == 672
            and older == Decimal(summary["older_unresolved_usd"]) == RESERVATION
            and spent + pending + older == Decimal(summary["total_exposure_usd"]),
            "AGGREGATE_ACCOUNTING_MISMATCH")
    return plan, setup, old


def closeout(plan_root: Path, latest: Path, output: Path, plan: dict, setup: dict,
             old: list[dict], cap: Decimal, request, *, live: bool) -> dict:
    require(not (plan_root / MARKER).exists(), "HOLDOUT_CLOSEOUT_ALREADY_STARTED")
    require(not output.exists(), "OUTPUT_ALREADY_EXISTS")
    require(not output.resolve().is_relative_to(latest.resolve())
            and not output.resolve().is_relative_to(plan_root.resolve()), "OUTPUT_INSIDE_FROZEN_EVIDENCE")
    campaign = CarryCampaign(cap, request, latest, setup)
    require(cap - campaign.spent - campaign.pending - campaign.older_exposure >= RESERVATION,
            "CAMPAIGN_RESERVATION_LIMIT")
    schedule = [{"ordinal": i, **item} for i, item in enumerate(plan["holdout_order"], 1) if i > len(old)]
    amendment = {"version": VERSION, "latest_tree": LATEST_TREE, "started_plan_tree": STARTED_PLAN_TREE,
                 "plan_sha256": file_hash(plan_root / "plan.json"), "source_sha256": source_hashes(),
                 "remaining": schedule, "cap_usd": str(cap), "previous_totals": campaign.totals(),
                 "older_unresolved_usd": str(campaign.older_exposure),
                 "policy": "No replacement or replay; retain only new HTTP_502 under existing cap; stop on other infrastructure errors",
                 "output": str(output.resolve()), "live": live}
    # Exclusive, fsynced marker written before any model dispatch.
    if live:
        write(plan_root / MARKER, amendment)
    shutil.copytree(latest, output)
    (output / "summary.json").rename(output / "previous-summary.json")
    write(output / "holdout-closeout-setup.json", amendment)
    rows = list(old)
    stop = None
    try:
        for slot in schedule:
            ordinal = slot["ordinal"]
            item = {k: v for k, v in slot.items() if k != "ordinal"}
            row = evaluate_holdout(plan_root, output, item, campaign, ordinal)
            rows.append(row)
            if row["status"] == "DUPLICATE_RESPONSE_ID":
                raise ProviderError("DUPLICATE_RESPONSE_ID")
            if row["infra_invalid"]:
                require(may_continue_502(output / f"holdout-{ordinal:02d}"), "HOLDOUT_INFRA_STOP")
    except (ProviderError, OSError, ValueError, sqlite3.Error) as exc:
        stop = str(exc) if isinstance(exc, ProviderError) else "LOCAL_HOLDOUT_FAILURE"
    totals = campaign.totals()
    # A partial scope can have receipts without a result. It is not an unattempted slot.
    recorded = {r["ordinal"] for r in rows}
    incomplete = [s["ordinal"] for s in schedule if s["ordinal"] not in recorded
                  and (output / f"holdout-{s['ordinal']:02d}").exists()]
    missing = [s["ordinal"] for s in schedule if s["ordinal"] not in recorded and s["ordinal"] not in incomplete]
    accounted = False
    try:
        spent, pending, calls, _ = receipt_totals(output)
        accounted = (spent == Decimal(totals["estimated_usd"]) and pending == Decimal(totals["unresolved_reserved_usd"])
                     and calls == totals["calls_reserved"])
    except (ProviderError, OSError, ValueError, KeyError, TypeError):
        pass  # Preserve anomalous receipts; do not certify accounting.
    if not accounted and stop is None:
        stop = "AGGREGATE_RECEIPT_INVALID"
    summary = load(output / "previous-summary.json")
    exhausted = len(rows) == len(plan["holdout_order"])
    summary.update(holdout_closeout_version=VERSION, retained_holdout_slots=len(old),
                   holdout_recorded=len(rows), holdout=[holdout_view(r) for r in rows],
                   holdout_verified=sum(r["valid"] and not r["infra_invalid"] for r in rows),
                   holdout_infra_invalid=sum(r["infra_invalid"] for r in rows),
                   holdout_unattempted_ordinals=missing, holdout_incomplete_ordinals=incomplete,
                   holdout_new_infra_invalid_ordinals=[r["ordinal"] for r in rows[len(old):] if r["infra_invalid"]],
                   schedule_exhausted=exhausted, complete=False, stop=stop,
                   accounting_reconciled=accounted, previous_stop="HOLDOUT_INFRA_STOP",
                   finished_utc=datetime.now(timezone.utc).isoformat(),
                   total_exposure_usd=str(Decimal(totals["estimated_usd"])+Decimal(totals["unresolved_reserved_usd"])+campaign.older_exposure),
                   **totals)
    write(output / "summary.json", summary)
    require(preserved(latest, output, renamed_summary="previous-summary.json"), "PREVIOUS_EVIDENCE_CHANGED")
    return summary


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["check", "run"])
    for name in ("plan", "original", "latest", "original-qualification", "continuation-qualification"):
        p.add_argument("--"+name, type=Path, required=True)
    p.add_argument("--output", type=Path)
    p.add_argument("--max-usd")
    p.add_argument("--live", action="store_true")
    p.add_argument("--confirm-credit-only", action="store_true")
    a = p.parse_args()
    try:
        plan, setup, old = validate_holdout(a.plan, a.original, a.latest, a.original_qualification, a.continuation_qualification)
        if a.phase == "check":
            require(not any((a.output, a.max_usd, a.live, a.confirm_credit_only)), "CHECK_IS_OFFLINE_ONLY")
            print(canonical({"status": "reviewed_holdout_valid", "retained": len(old),
                             "remaining": plan["holdout_order"][len(old):], "inference_calls": 0}))
            return 0
        require(all((a.output, a.max_usd, a.live, a.confirm_credit_only)), "LIVE_ADMISSION_REQUIRED")
        cap = cap_value(a.max_usd)
        require(not a.output.exists(), "OUTPUT_ALREADY_EXISTS")
        require(cap >= Decimal("2.31981338") + RESERVATION, "CAMPAIGN_RESERVATION_LIMIT")
        provider = SubQ(os.getenv("SUBQ_API_KEY", ""))
        require(provider.discover()["status"] == "available", "MODEL_NOT_LISTED")
        result = closeout(a.plan, a.latest, a.output, plan, setup, old, cap, provider.complete, live=True)
        print(canonical({"report": str(a.output / "summary.json"), **result}))
        return 0 if result["schedule_exhausted"] and result["accounting_reconciled"] and result["stop"] is None else 2
    except (ProviderError, OSError, ValueError, KeyError, TypeError, sqlite3.Error) as exc:
        print(canonical({"status": "blocked", "error": str(exc) if isinstance(exc, ProviderError) else "LOCAL_HOLDOUT_FAILURE"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
