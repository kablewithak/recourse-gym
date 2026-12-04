"""Continue the reviewed G4.7 archive without replacing any attempted slot."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import os
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory

from .experience import Campaign
from .provider import NATIVE_VERSION, RESERVATION, Meter, ProviderError, SubQ, canonical, cap_value, strict_json
from .replication import VERSION, acquire, evaluate, evaluate_holdout, matched_notes, prepare, summarize
from .study import file_hash, require, source_hashes, write
from .trusted import read, snapshot_digest, verify
from .reward import score

# Exact reviewed operator archive. Do not re-freeze it against new source hashes.
ORIGINAL_COMMIT = "1cfac2b5941d061f7534484c4d886f50e6ed7ba8"
PLAN_TREE = "4d4e9cee23cbed4004e9d7c358ac2f52585e872bda652301c366c35a2c8c09a5"
CAMPAIGN_TREE = "69f15aabb8940e244c12db5ace91f51dd7da503b0e77db65fcc94abe7c84be65"
QUALIFICATION_HASH = "a0a271e78116837575b3d3cfbbf2a31174f80cb0099722724910988cab7bdf95"
CONTINUATION_VERSION = "g47-reviewed-prefix-continuation-v1"
MARKER = "continuation-started.json"


def load(path: Path) -> dict:
    return strict_json(path.read_bytes())


def tree_digest(root: Path) -> str:
    require(root.is_dir() and not root.is_symlink(), "ARCHIVE_DIRECTORY_MISSING")
    paths = sorted(root.rglob("*"))
    require(not any(p.is_symlink() for p in paths), "ARCHIVE_LINK_DENIED")
    files = {p.relative_to(root).as_posix(): file_hash(p) for p in paths if p.is_file()}
    return sha256(canonical(files).encode()).hexdigest()


def receipt_totals(root: Path) -> tuple[Decimal, Decimal, int, set[str]]:
    """Use recorded reservations/settlements, not guessed provider charges."""
    from .provider import Usage
    spent = pending = Decimal(0)
    calls = 0
    ids: set[str] = set()
    for path in sorted(root.rglob("calls.jsonl")):
        rows = [strict_json(line) for line in path.read_bytes().splitlines()]
        require(rows and rows[0]["type"] == "run", "RECEIPT_SHAPE")
        active = None
        sequence = 0
        for row in rows[1:]:
            kind = row["type"]
            if kind == "reserved":
                require(active is None and row["call"] == sequence+1 and Decimal(row["reserved_usd"]) == RESERVATION, "RECEIPT_RESERVATION")
                active = row["call"]
                sequence += 1
                calls += 1
            elif kind == "settled":
                require(active == row["call"] and active is not None, "RECEIPT_SETTLEMENT")
                u = row["usage"]
                cost = Usage(u["prompt_tokens"], u["completion_tokens"], u["cached_tokens"], u["reasoning_tokens"]).usd
                rid = row["response_id"]
                require(cost == Decimal(row["estimated_usd"]) and rid and rid not in ids, "RECEIPT_USAGE_OR_ID")
                ids.add(rid)
                spent += cost
                active = None
            elif kind == "uncertain":
                require(active == row["call"] and active is not None and row is rows[-1] and Decimal(row["reserved_usd"]) == RESERVATION, "RECEIPT_UNCERTAINTY")
            else:
                require(kind in {"decision", "invalid_decision", "public_step"} and active is None, "RECEIPT_EVENT")
        if active is not None:
            require(rows[-1]["type"] == "uncertain", "RECEIPT_UNFINISHED")
            pending += RESERVATION
    return spent, pending, calls, ids


def validate_reviewed(plan_root: Path, original: Path, qualification: Path) -> tuple[dict, dict, list[dict]]:
    """Immutable archive binding plus a fresh deterministic plan/witness verification."""
    require(not (plan_root / MARKER).exists(), "CONTINUATION_ALREADY_STARTED")
    require(tree_digest(plan_root) == PLAN_TREE and tree_digest(original) == CAMPAIGN_TREE, "REVIEWED_ARCHIVE_MISMATCH")
    require(file_hash(qualification / "report.json") == QUALIFICATION_HASH, "QUALIFICATION_RECEIPT_MISMATCH")
    q = load(qualification / "report.json")
    require(q["valid"] and len(q["checks"]) == 32 and all(q["checks"].values()) and q["offline_trials"] == 72 and q["offline_holdout"] == 18, "QUALIFICATION_INVALID")
    plan = load(plan_root / "plan.json")
    setup = load(original / "setup.json")
    summary = load(original / "summary.json")
    frozen = plan["source_sha256"]
    current = source_hashes()
    require(plan["commit"] == ORIGINAL_COMMIT and all(current.get(k) == v for k, v in frozen.items()) and set(current)-set(frozen) == {"continuation.py", "continuation_qualification.py"}, "FROZEN_SOURCE_MISMATCH")
    with TemporaryDirectory() as tmp:
        expected = prepare(Path(tmp) / "plan", ORIGINAL_COMMIT)
        # Only the continuation controller and its qualification were added.
        expected["source_sha256"] = frozen
        require(canonical(plan) == canonical(expected), "FROZEN_PLAN_MISMATCH")
    require(setup["plan"] == plan and setup["plan_sha256"] == file_hash(plan_root / "plan.json"), "SETUP_MISMATCH")
    for v in plan["variants"]:
        c = v["case"]
        require(snapshot_digest(plan_root / f"{c}.sqlite3") == v["genesis_digest"] and snapshot_digest(plan_root / f"{c}-reference.sqlite3") == v["reference_digest"] and verify(plan_root / f"{c}-reference.sqlite3")["valid"], "FROZEN_WORLD_MISMATCH")
    acquisitions = []
    for i, item in enumerate(plan["acquisition_order"][:5]):
        root = original / item["id"]
        a = load(root / "acquisition.json")
        require(all(a[k] == v for k,v in item.items()), "ACQUISITION_ORDER_MISMATCH")
        prefix = root / "prefix" / "episode.sqlite3"
        require(snapshot_digest(prefix) == a["prefix_digest"], "PREFIX_MISMATCH")
        if i < 4:
            checkpoint = root / "post" / "episode.sqlite3"
            witness = root / "witness.sqlite3"
            before, after = read(prefix)[1], read(checkpoint)[1]
            notes, size = matched_notes(a["post"]["history"], a["assessment"])
            require(a["eligible"] and a["status"] == "eligible" and len(after) == len(before)+1 and after[:len(before)] == before and snapshot_digest(checkpoint) == a["checkpoint_digest"] and snapshot_digest(witness) == a["witness_digest"] and verify(witness)["valid"] and score(witness, checkpoint=checkpoint, reference_cost=a["reference_cost"]) == a["witness_grade"] and a["notes"] == notes and a["initial_request_bytes"] == size, "ACQUIRED_WITNESS_MISMATCH")
        else:
            require(not a["eligible"] and a["status"] == "infra_invalid" and a["prefix"]["status"] == "HTTP_502", "FAILED_SLOT_MISMATCH")
        acquisitions.append(a)
    spent,pending,calls,_ = receipt_totals(original)
    require(summary["acquisitions_recorded"] == 5 and summary["eligible_checkpoints"] == 4 and summary["trials_recorded"] == summary["holdout_recorded"] == 0 and summary["stop"] == "ACQUISITION_INFRA_STOP" and spent == Decimal(summary["estimated_usd"]) and pending == RESERVATION == Decimal(summary["unresolved_reserved_usd"]) and calls == summary["calls_reserved"], "ORIGINAL_ACCOUNTING_MISMATCH")
    return plan, setup, acquisitions


class CarryCampaign(Campaign):
    """Explicitly carry uncertain reservations; individual Meter remains fail-closed."""
    def __init__(self, cap: Decimal, request, original: Path, setup: dict):
        super().__init__(cap, request)
        self.spent, self.pending, self.calls, self.response_ids = receipt_totals(original)
        self.older_exposure = Decimal(setup["prior_charge"]["carried_unresolved_reservation_usd"])

    def meter(self, root: Path, calls: int, *, protocol: str = NATIVE_VERSION) -> Meter:
        available = self.cap - self.spent - self.pending - self.older_exposure
        require(self.active is None and available >= RESERVATION, "CAMPAIGN_RESERVATION_LIMIT")
        self.active = Meter(root, min(Decimal("1.50"), available), calls, protocol=protocol, response_ids=self.response_ids)
        return self.active


def may_continue_502(root: Path) -> bool:
    """One failed request in this slot, never repeat it; all other infra stops remain."""
    unknown = []
    for p in root.rglob("calls.jsonl"):
        rows = [strict_json(l) for l in p.read_bytes().splitlines()]
        unknown.extend(r for r in rows if r["type"] == "uncertain")
    return len(unknown) == 1 and unknown[0]["error"] == "HTTP_502" and Decimal(unknown[0]["reserved_usd"]) == RESERVATION


def continue_campaign(plan_root: Path, original: Path, output: Path, plan: dict, setup: dict, acquisitions: list[dict], cap: Decimal, request, *, live: bool) -> dict:
    require(not output.exists(), "OUTPUT_ALREADY_EXISTS")
    require(not output.resolve().is_relative_to(original.resolve()) and not output.resolve().is_relative_to(plan_root.resolve()), "OUTPUT_INSIDE_FROZEN_EVIDENCE")
    campaign = CarryCampaign(cap, request, original, setup)
    require(campaign.cap - campaign.spent - campaign.pending - campaign.older_exposure >= RESERVATION, "CAMPAIGN_RESERVATION_LIMIT")
    if live:
        write(plan_root / MARKER, {"version": CONTINUATION_VERSION, "original_tree": CAMPAIGN_TREE, "plan_tree": PLAN_TREE, "output": str(output.resolve()), "cap_usd": str(cap)})
    shutil.copytree(original, output)
    (output / "summary.json").rename(output / "original-summary.json")
    write(output / "continuation-setup.json", {"version": CONTINUATION_VERSION, "original_commit": ORIGINAL_COMMIT, "original_tree": CAMPAIGN_TREE, "plan_tree": PLAN_TREE, "source_sha256": source_hashes(), "previous_totals": campaign.totals(), "older_unresolved_usd": str(campaign.older_exposure), "cap_usd": str(cap), "started_utc": datetime.now(timezone.utc).isoformat(), "retained_acquisition_ids": [a["id"] for a in acquisitions], "policy": "retain HTTP_502 slots; carry full reservation; no retry; continue other frozen slots under cap"})
    acquisitions = list(acquisitions)
    trials, holdout, order, invalid = [], [], [], []
    stop = None
    try:
        for item in plan["acquisition_order"][len(acquisitions):]:
            a = acquire(plan_root, output, item, campaign)
            acquisitions.append(a)
            if a["status"] == "infra_invalid":
                invalid.append(item["id"])
                require(may_continue_502(output / item["id"]), "ACQUISITION_INFRA_STOP")
        eligible = {a["id"]: a for a in acquisitions if a["eligible"]}
        order = [t for t in plan["evaluation_order"] if t["id"] in eligible]
        write(output / "evaluation-manifest.json", {"order": order, "acquisitions": [{"id": a["id"], "eligible": a["eligible"], "sha256": file_hash(output / a["id"] / "acquisition.json")} for a in acquisitions]})
        for i,item in enumerate(order,1):
            row = evaluate(output, item, eligible[item["id"]], campaign, i)
            trials.append(row)
            if row["infra_invalid"]:
                key = f"trial-{i:03d}"
                invalid.append(key)
                require(may_continue_502(output / key), "EVALUATION_INFRA_STOP")
        for i,item in enumerate(plan["holdout_order"],1):
            row = evaluate_holdout(plan_root, output, item, campaign, i)
            holdout.append(row)
            if row["infra_invalid"]:
                key = f"holdout-{i:02d}"
                invalid.append(key)
                require(may_continue_502(output / key), "HOLDOUT_INFRA_STOP")
    except (ProviderError, OSError, ValueError, sqlite3.Error) as exc:
        stop = str(exc) if isinstance(exc, ProviderError) else "LOCAL_CONTINUATION_FAILURE"
    pairs, per_acquisition = summarize(acquisitions, trials)
    gaps = [a["gap_B_minus_A"] for a in per_acquisition if a["gap_B_minus_A"] is not None]
    exhausted = stop is None and len(acquisitions) == len(plan["acquisition_order"]) and len(trials) == len(order) and len(holdout) == len(plan["holdout_order"])
    totals = campaign.totals()
    summary = {"version": VERSION, "continuation_version": CONTINUATION_VERSION, "acquisitions_planned": len(plan["acquisition_order"]), "acquisitions_recorded": len(acquisitions), "eligible_checkpoints": sum(a["eligible"] for a in acquisitions), "acquisition_infra_invalid": sum(a["status"] == "infra_invalid" for a in acquisitions), "eligible_trials_planned": len(order), "trials_recorded": len(trials), "trial_infra_invalid": sum(r["infra_invalid"] for r in trials), "pairs": pairs, "per_acquisition": per_acquisition, "matched_pairs": len(pairs), "pooled_gap_B_minus_A": sum(p["gap_B_minus_A"] for p in pairs)/len(pairs) if pairs else None, "mean_acquisition_gap_B_minus_A": sum(gaps)/len(gaps) if gaps else None, "holdout_planned": len(plan["holdout_order"]), "holdout_recorded": len(holdout), "holdout": [{k:r[k] for k in ("case","repetition","valid","status","infra_invalid","grade","actions","estimated_usd")} for r in holdout], "holdout_verified": sum(r["valid"] and not r["infra_invalid"] for r in holdout), "holdout_infra_invalid": sum(r["infra_invalid"] for r in holdout), "schedule_exhausted": exhausted, "complete": exhausted and len(pairs)*2 == len(order) and not invalid, "evidence_available": bool(pairs), "retained_original_slots": 5, "new_infra_invalid_slots": invalid, "stop": stop, "finished_utc": datetime.now(timezone.utc).isoformat(), "older_unresolved_usd": str(campaign.older_exposure), "total_exposure_usd": str(Decimal(totals["estimated_usd"])+Decimal(totals["unresolved_reserved_usd"])+campaign.older_exposure), **totals}
    write(output / "summary.json", summary)
    return summary



def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["check", "run"])
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--original", type=Path, required=True)
    p.add_argument("--qualification", type=Path, required=True)
    p.add_argument("--output", type=Path)
    p.add_argument("--max-usd")
    p.add_argument("--live", action="store_true")
    p.add_argument("--confirm-credit-only", action="store_true")
    a = p.parse_args()
    try:
        plan, setup, acquired = validate_reviewed(a.plan, a.original, a.qualification)
        if a.phase == "check":
            require(not any((a.output, a.max_usd, a.live, a.confirm_credit_only)), "CHECK_IS_OFFLINE_ONLY")
            print(canonical({"status": "reviewed_prefix_valid", "retained_slots": len(acquired), "eligible": sum(x["eligible"] for x in acquired), "inference_calls": 0}))
            return 0
        require(all((a.output, a.max_usd, a.live, a.confirm_credit_only)), "LIVE_ADMISSION_REQUIRED")
        cap = cap_value(a.max_usd)
        require(not a.output.exists(), "OUTPUT_ALREADY_EXISTS")
        provider = SubQ(os.getenv("SUBQ_API_KEY", ""))
        require(provider.discover()["status"] == "available", "MODEL_NOT_LISTED")
        result = continue_campaign(a.plan, a.original, a.output, plan, setup, acquired, cap, provider.complete, live=True)
        print(canonical({"report": str(a.output / "summary.json"), **result}))
        return 0 if result["schedule_exhausted"] else 2
    except (OSError, ValueError, KeyError, TypeError, ProviderError, sqlite3.Error) as exc:
        print(canonical({"status": "blocked", "error": str(exc) if isinstance(exc, ProviderError) else "LOCAL_CONTINUATION_FAILURE"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
