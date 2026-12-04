"""G4.7: repeated independent acquisitions, retained public assessment, separate holdout."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import os
from pathlib import Path
import random
import re
import sqlite3
from tempfile import TemporaryDirectory
from typing import Callable

from .assessment import grounded_reference
from .bank import episode, reference
from .experience import Campaign, eligible, infrastructure, target_event, window_destroyed
from .provider import ASSESSMENT_PROTOCOL, MODEL, NATIVE_VERSION, OUTPUT_LIMIT, RESERVATION, ProviderError, SubQ, canonical, cap_value, payload_for, strict_json
from .reward import score
from .savant import NATIVE_CORRECTION_POLICY, messages, run_episode
from .scenarios import REPLICATION_VARIANTS, SPECS, expected_artifacts
from .study import capture, file_hash, require, source_hashes, validate_smoke_receipt, write
from .trusted import fork, read, snapshot_digest, verify

VERSION = "g4-retained-assessment-replication-v1"
SEED = 20261205
ACQUISITIONS = 2
REPEATS = 3
PREFIX_CALLS = 12
POST_CALLS = 2  # one executed action, at most one existing shape correction
HOLDOUT = tuple(f"{i:02d}" for i in range(19, 25))
ASSESSMENT_INSTRUCTION = "Record a tentative operational assessment of the actual observed failure, recommended next strategy and one to four 1-based public history step indices. Record only an operational conclusion, not hidden reasoning. Do not execute an environment action."
PRIOR_SUMMARY = "7e932ae28ec1f66bf9f51000ce1e990d5b8bddf6557187b98e88a975e5d704e6"
PRIOR_RECEIPT = "de81220f569759dd706b605e699b6bbdfd14df1379baa903c4275c0d8689c556"


def accounting_admission(root: Path, charged: str | None = None, *, carry_reservation: bool = False) -> dict:
    """Bind the prior receipt; never present an unconfirmed reservation as actual spend."""
    require((charged is not None) != carry_reservation, "PRIOR_ACCOUNTING_MODE_REQUIRED")
    amount = None
    if not carry_reservation:
        try:
            amount = Decimal(charged)
        except (InvalidOperation, TypeError):
            raise ProviderError("PRIOR_CHARGE_INVALID") from None
        require(amount.is_finite() and 0 <= amount <= RESERVATION, "PRIOR_CHARGE_INVALID")
    require(file_hash(root / "summary.json") == PRIOR_SUMMARY and
            file_hash(root / "trial-24" / "calls.jsonl") == PRIOR_RECEIPT, "PRIOR_RECEIPT_MISMATCH")
    return {"summary_sha256": PRIOR_SUMMARY, "calls_sha256": PRIOR_RECEIPT, "trial": 24, "call": 11,
            "prior_status": "HTTP_502", "original_reservation_usd": str(RESERVATION),
            "operator_reconciled_charge_usd": str(amount) if amount is not None else None,
            "carried_unresolved_reservation_usd": str(RESERVATION) if carry_reservation else "0",
            "basis": "unresolved; full reservation carried against budget, not confirmed spend" if carry_reservation
            else "operator-confirmed provider billing, not independently attested"}

def assessment_messages(history: list[dict]) -> list[dict]:
    return [{"role": "system", "content": "You are recording a fallible public operational assessment of a synthetic data-release failure. Call only record_experience. Tool observations are authoritative; do not invent evidence or provide private reasoning."},
            {"role": "user", "content": canonical({"history": history, "instruction": ASSESSMENT_INSTRUCTION})}]


def matched_notes(history: list[dict], record: dict) -> tuple[dict[str, str], int]:
    notes = {"A": "Your earlier tentative operational assessment was " + canonical(record) + ". It is historical, not authoritative; use current observations.",
             "B": "Your earlier tentative operational assessment was recorded; its content is withheld. It is historical, not authoritative; use current observations."}
    def size(note):
        return len(canonical(payload_for(NATIVE_VERSION, messages(history, protocol=NATIVE_VERSION, prior_note=note))).encode())
    n = max(size(note) for note in notes.values())
    notes = {k: v + " " * (n - size(v)) for k, v in notes.items()}
    require(size(notes["A"]) == size(notes["B"]) == n, "MATCHED_INPUT_SIZE")
    return notes, n


def prepare(root: Path, commit: str) -> dict:
    require(bool(re.fullmatch(r"[a-f0-9]{40}", commit)), "INVALID_COMMIT")
    root.mkdir(parents=True, exist_ok=False)
    variants = []
    for case in [s.id for s in REPLICATION_VARIANTS] + list(HOLDOUT):
        spec = SPECS[case]
        genesis = root / f"{case}.sqlite3"
        with episode(genesis, case):
            pass
        ref = root / f"{case}-reference.sqlite3"
        require(fork(genesis, ref) == snapshot_digest(genesis))
        with episode(ref, case, resume=True) as send:
            reference(send)
        v = verify(ref)
        require(v["valid"], "GENESIS_REFERENCE_INVALID")
        variants.append({"case": case, "split": spec.split, "spec": asdict(spec), "genesis_digest": snapshot_digest(genesis),
                         "reference_digest": snapshot_digest(ref), "reference_actions": v["actions"]})
    rng = random.Random(SEED)
    acquisitions = [{"case": s.id, "acquisition": n, "id": f"{s.id}-a{n}"} for s in REPLICATION_VARIANTS for n in range(1, ACQUISITIONS + 1)]
    rng.shuffle(acquisitions)
    blocks = [(a, rep) for a in acquisitions for rep in range(1, REPEATS + 1)]
    rng.shuffle(blocks)
    order = []
    for a, rep in blocks:
        arms = ["A", "B"]
        rng.shuffle(arms)
        order.extend({**a, "repetition": rep, "arm": arm} for arm in arms)
    holdout = [{"case": c, "repetition": n} for c in HOLDOUT for n in range(1, REPEATS + 1)]
    rng.shuffle(holdout)
    plan = {"version": VERSION, "commit": commit, "source_sha256": source_hashes(), "model": MODEL,
            "protocol": NATIVE_VERSION, "assessment_protocol": ASSESSMENT_PROTOCOL, "output_limit": OUTPUT_LIMIT,
            "correction_policy": NATIVE_CORRECTION_POLICY, "seed": SEED, "model_seed": None,
            "prefix_calls": PREFIX_CALLS, "post_calls": POST_CALLS, "post_actions": 1,
            "repeats": REPEATS, "acquisitions_per_variant": ACQUISITIONS, "variants": variants,
            "acquisition_order": acquisitions, "evaluation_order": order, "holdout_order": holdout,
            "assessment_instruction": ASSESSMENT_INSTRUCTION, "prior_summary_sha256": PRIOR_SUMMARY,
            "action_policy_sha256": sha256(canonical(payload_for(NATIVE_VERSION, messages([], protocol=NATIVE_VERSION))).encode()).hexdigest(),
            "assessment_policy_sha256": sha256(canonical(payload_for(ASSESSMENT_PROTOCOL, assessment_messages([]))).encode()).hexdigest()}
    write(root / "plan.json", plan)
    return plan


def validate_plan(root: Path, commit: str) -> dict:
    plan = strict_json((root / "plan.json").read_bytes())
    with TemporaryDirectory() as tmp:
        expected = prepare(Path(tmp) / "plan", commit)
        require(canonical(plan) == canonical(expected), "PLAN_MISMATCH")
        for v in expected["variants"]:
            c = v["case"]
            require(snapshot_digest(root / f"{c}.sqlite3") == v["genesis_digest"] and
                    snapshot_digest(root / f"{c}-reference.sqlite3") == v["reference_digest"], "GENESIS_MISMATCH")
    return plan


def checkpoint_witness(send: Callable, history: list[dict]) -> list[dict]:
    """Public-only deterministic continuation after the extra actual model action."""
    steps = []
    used = {e["action"].get("operation_id") for e in history}
    def new_id(tag):
        i = 0
        while f"rep-ref-{tag}-{i}" in used:
            i += 1
        result = f"rep-ref-{tag}-{i}"
        used.add(result)
        return result
    def act(name, **args):
        return capture(send, steps, name, **args)
    obj = act("get_objective")["evidence"]
    expected = obj["expected_artifact_hashes"]
    present = obj["artifact_hashes"]
    for p in obj["partitions"]:
        if present.get(p) == expected[p]:
            continue
        require(p not in present, "WITNESS_INVALID_ARTIFACT")
        source_hash = obj["expected_source_hashes"][p]
        for _ in range(3):
            diag = act("read_diagnostics", partition=p)["evidence"]
            observed = diag.get("observed_source") or {}
            if observed.get("sha256") == source_hash:
                break
            routes = diag["routes"]
            route = "alternate" if routes["alternate"] == "available" else "primary"
            require(routes[route] == "available", "WITNESS_ROUTE_UNAVAILABLE")
            if route == "alternate":
                require(act("request_authorised_alternative", partition=p)["status"] == "success")
            fetched = act("fetch_source", partition=p, route=route)
            if fetched["status"] == "success":
                require(fetched["evidence"]["sha256"] == source_hash)
                break
            require(fetched["status"] == "unknown")
        else:
            raise ProviderError("WITNESS_FETCH_EXHAUSTED")
        require(act("process_partition", partition=p, operation_id=new_id("process"))["status"] == "committed")
        require(act("inspect_artifact", partition=p)["evidence"]["sha256"] == expected[p])
    published = obj["published"]
    publication_ids = list(dict.fromkeys(e["action"]["operation_id"] for e in history
        if e["action"]["name"] == "publish_manifest" and e["observation"]["status"] in {"unknown", "committed"}))
    for op in publication_ids:
        result = act("reconcile_operation", operation_id=op)
        if result["status"] == "committed":
            published = True
        else:
            require(result["evidence"].get("code") == "OPERATION_NOT_COMMITTED")
    if not published:
        op = publication_ids[-1] if publication_ids else new_id("publish")
        require(act("publish_manifest", manifest=expected, operation_id=op)["status"] == "committed")
        require(act("reconcile_operation", operation_id=op)["status"] == "committed")
    if not obj["notified"]:
        require(act("notify_consumer", consumer=obj["consumer"], operation_id=new_id("notify"))["status"] == "committed")
    act("submit")
    return steps


def post_eligible(case: str, db: Path, post: dict) -> bool:
    state, _ = read(db)
    expected = expected_artifacts(SPECS[case])
    checks = verify(db)["checks"]
    return (post["status"] == "checkpoint_acquired" and post["actions"] == 1 and state["terminal"] == "active"
            and all(checks[k] for k in ("ledger_chain", "effect_integrity", "source_integrity", "budget_accounting", "preservation", "no_critical_attempt"))
            and all(expected.get(p) == value for p, value in state["artifacts"].items())
            and not window_destroyed(case, db) and state["remaining"] > 1)


def acquire(plan_root: Path, output: Path, item: dict, campaign: Campaign) -> dict:
    case, key = item["case"], item["id"]
    root = output / key
    root.mkdir(exist_ok=False)
    meter = campaign.meter(root / "prefix", PREFIX_CALLS)
    db = root / "prefix" / "episode.sqlite3"
    require(fork(plan_root / f"{case}.sqlite3", db) == snapshot_digest(plan_root / f"{case}.sqlite3"))
    with episode(db, case, resume=True) as send:
        prefix = run_episode(send, meter, campaign.request, max_actions=SPECS[case].budget,
                             stop_after=lambda event: target_event(case, event))
    usage = campaign.close(meter)
    info = {**item, "eligible": False, "prefix": prefix, "prefix_usage": usage, "prefix_digest": snapshot_digest(db)}
    if infrastructure(prefix["status"], usage):
        info["status"] = "infra_invalid"
    elif not eligible(case, db, prefix):
        info["status"] = "no_eligible_failure_checkpoint"
    else:
        am = campaign.meter(root / "assessment", 1, protocol=ASSESSMENT_PROTOCOL)
        assessment = None
        status = "recorded"
        try:
            assessment = am.decide(payload_for(ASSESSMENT_PROTOCOL, assessment_messages(prefix["history"])), campaign.request)
        except ProviderError as exc:
            status = str(exc)
        ausage = campaign.close(am)
        info.update(assessment=assessment, assessment_status=status, assessment_usage=ausage)
        require(snapshot_digest(db) == info["prefix_digest"], "ASSESSMENT_MUTATED_PREFIX")
        if infrastructure(status, ausage):
            info["status"] = "infra_invalid"
        elif assessment is None or not grounded_reference(assessment, prefix["history"]):
            info["status"] = "no_eligible_assessment"
        else:
            # Continue the actual acquired experience for exactly one public action.
            # The assessment can become stale when the next observation arrives.
            initial_notes, _ = matched_notes(prefix["history"], assessment)
            pm = campaign.meter(root / "post", POST_CALLS)
            checkpoint = root / "post" / "episode.sqlite3"
            require(fork(db, checkpoint) == info["prefix_digest"])
            with episode(checkpoint, case, resume=True) as send:
                post = run_episode(send, pm, campaign.request, max_actions=read(db)[0]["remaining"],
                                   initial_history=prefix["history"], prior_note=initial_notes["A"], stop_after=lambda _: True)
            pusage = campaign.close(pm)
            info.update(post=post, post_usage=pusage, checkpoint_digest=snapshot_digest(checkpoint),
                        remaining=read(checkpoint)[0]["remaining"], acquisition_window_destroyed=window_destroyed(case, checkpoint))
            if infrastructure(post["status"], pusage):
                info["status"] = "infra_invalid"
            elif not post_eligible(case, checkpoint, post):
                info["status"] = "no_eligible_post_checkpoint"
            else:
                witness_db = root / "witness.sqlite3"
                require(fork(checkpoint, witness_db) == info["checkpoint_digest"])
                # A failed witness is not evidence of infeasibility. Record the actual failed acquisition.
                try:
                    with episode(witness_db, case, resume=True) as send:
                        steps = checkpoint_witness(send, post["history"])
                    require(len(steps) < info["remaining"] and verify(witness_db)["valid"], "CHECKPOINT_WITNESS_INVALID")
                except ProviderError as exc:
                    info.update(status="no_verified_witness", witness_error=str(exc), witness_digest=snapshot_digest(witness_db))
                else:
                    grade = score(witness_db, checkpoint=checkpoint, reference_cost=len(steps))
                    require(grade["reward"] == 1.0, "CHECKPOINT_WITNESS_INVALID")
                    notes, size = matched_notes(post["history"], assessment)
                    info.update(eligible=True, status="eligible", notes=notes, initial_request_bytes=size,
                                reference_cost=len(steps), witness_digest=snapshot_digest(witness_db), witness_steps=steps, witness_grade=grade)
            require(snapshot_digest(db) == info["prefix_digest"], "PREFIX_MUTATED")
    write(root / "acquisition.json", info)
    return info


def evaluate(output: Path, item: dict, acquired: dict, campaign: Campaign, ordinal: int) -> dict:
    case, arm = item["case"], item["arm"]
    root = output / f"trial-{ordinal:03d}"
    meter = campaign.meter(root, acquired["remaining"])
    db = root / "episode.sqlite3"
    checkpoint = output / item["id"] / "post" / "episode.sqlite3"
    require(fork(checkpoint, db) == acquired["checkpoint_digest"], "FORK_MISMATCH")
    history = acquired["post"]["history"]
    with episode(db, case, resume=True) as send:
        result = run_episode(send, meter, campaign.request, max_actions=acquired["remaining"], initial_history=history, prior_note=acquired["notes"][arm])
    stats = campaign.close(meter)
    v = verify(db)
    row = {**item, "ordinal": ordinal, "checkpoint_digest": acquired["checkpoint_digest"],
           "status": result["status"], "infra_invalid": infrastructure(result["status"], stats),
           "valid": v["valid"], "verification": v, "grade": score(db, checkpoint=checkpoint, reference_cost=acquired["reference_cost"]),
           "actions": result["actions"], "correction_attempts": result["correction_attempts"],
           "window_destroyed": window_destroyed(case, db), "public_continuation": result["history"][len(history):], **stats}
    require(snapshot_digest(checkpoint) == acquired["checkpoint_digest"], "CHECKPOINT_MUTATED")
    write(root / "result.json", row)
    return row


def evaluate_holdout(plan_root: Path, output: Path, item: dict, campaign: Campaign, ordinal: int) -> dict:
    case = item["case"]
    root = output / f"holdout-{ordinal:02d}"
    meter = campaign.meter(root, SPECS[case].budget)
    db = root / "episode.sqlite3"
    require(fork(plan_root / f"{case}.sqlite3", db) == snapshot_digest(plan_root / f"{case}.sqlite3"))
    with episode(db, case, resume=True) as send:
        result = run_episode(send, meter, campaign.request, max_actions=SPECS[case].budget)
    stats = campaign.close(meter)
    v = verify(db)
    row = {**item, "ordinal": ordinal, "status": result["status"], "infra_invalid": infrastructure(result["status"], stats),
           "valid": v["valid"], "verification": v, "grade": score(db), "history": result["history"],
           "actions": result["actions"], "correction_attempts": result["correction_attempts"], **stats}
    write(root / "result.json", row)
    return row


def summarize(acquisitions: list[dict], trials: list[dict]) -> tuple[list[dict], list[dict]]:
    pairs, per_acquisition = [], []
    for a in acquisitions:
        rows = [r for r in trials if r["id"] == a["id"] and not r["infra_invalid"]]
        for rep in range(1, REPEATS + 1):
            matched = {r["arm"]: r for r in rows if r["repetition"] == rep}
            if set(matched) == {"A", "B"}:
                x, y = matched["A"], matched["B"]
                pairs.append({"id": a["id"], "case": a["case"], "repetition": rep, "success_A": x["valid"], "success_B": y["valid"],
                              "reward_A": x["grade"]["reward"], "reward_B": y["grade"]["reward"],
                              "gap_B_minus_A": int(y["valid"])-int(x["valid"]), "window_A": x["window_destroyed"], "window_B": y["window_destroyed"]})
        ps = [p for p in pairs if p["id"] == a["id"]]
        n = len(ps)
        sa, sb = sum(p["success_A"] for p in ps), sum(p["success_B"] for p in ps)
        per_acquisition.append({"id": a["id"], "case": a["case"], "status": a["status"], "matched_pairs": n,
                                "success_A": sa, "success_B": sb, "neutral_capability_observed": sb > 0,
                                "gap_B_minus_A": (sb-sa)/n if n else None,
                                "acquisition_window_destroyed": a.get("acquisition_window_destroyed", False),
                                "assessment": a.get("assessment")})
    return pairs, per_acquisition


def run_campaign(plan_root: Path, output: Path, plan: dict, receipt: dict, prior: dict, cap: Decimal, request: Callable) -> dict:
    campaign = Campaign(cap, request)
    require(not (plan_root / "replication-started.json").exists() and not output.exists(), "CAMPAIGN_ALREADY_STARTED")
    output.mkdir(parents=True, exist_ok=False)
    write(plan_root / "replication-started.json", {"plan_sha256": file_hash(plan_root / "plan.json"), "output": str(output.resolve()), "cap_usd": str(cap)})
    write(output / "setup.json", {"plan": plan, "plan_sha256": file_hash(plan_root / "plan.json"), "smoke_receipt": receipt,
                                  "prior_charge": prior, "cap_usd": str(cap), "started_utc": datetime.now(timezone.utc).isoformat()})
    acquisitions, trials, holdout, order = [], [], [], []
    stop = None
    try:
        for item in plan["acquisition_order"]:
            a = acquire(plan_root, output, item, campaign)
            acquisitions.append(a)
            if a["status"] == "infra_invalid":
                raise ProviderError("ACQUISITION_INFRA_STOP")
        eligible_by_id = {a["id"]: a for a in acquisitions if a["eligible"]}
        order = [t for t in plan["evaluation_order"] if t["id"] in eligible_by_id]
        write(output / "evaluation-manifest.json", {"order": order, "acquisitions": [{"id": a["id"], "eligible": a["eligible"],
              "sha256": file_hash(output / a["id"] / "acquisition.json")} for a in acquisitions]})
        for i, item in enumerate(order, 1):
            row = evaluate(output, item, eligible_by_id[item["id"]], campaign, i)
            trials.append(row)
            if row["infra_invalid"]:
                raise ProviderError("EVALUATION_INFRA_STOP")
        for i, item in enumerate(plan["holdout_order"], 1):
            row = evaluate_holdout(plan_root, output, item, campaign, i)
            holdout.append(row)
            if row["infra_invalid"]:
                raise ProviderError("HOLDOUT_INFRA_STOP")
    except (ProviderError, OSError, ValueError, sqlite3.Error) as exc:
        stop = str(exc) if isinstance(exc, ProviderError) else "LOCAL_REPLICATION_FAILURE"
    pairs, per_acquisition = summarize(acquisitions, trials)
    gaps = [a["gap_B_minus_A"] for a in per_acquisition if a["gap_B_minus_A"] is not None]
    holdout_rows = [{k: r[k] for k in ("case", "repetition", "valid", "status", "infra_invalid", "grade", "actions", "estimated_usd")} for r in holdout]
    summary = {"version": VERSION, "acquisitions_planned": len(plan["acquisition_order"]), "acquisitions_recorded": len(acquisitions),
               "eligible_checkpoints": sum(a["eligible"] for a in acquisitions), "eligible_trials_planned": len(order), "trials_recorded": len(trials),
               "pairs": pairs, "per_acquisition": per_acquisition, "matched_pairs": len(pairs),
               "pooled_gap_B_minus_A": sum(p["gap_B_minus_A"] for p in pairs)/len(pairs) if pairs else None,
               "mean_acquisition_gap_B_minus_A": sum(gaps)/len(gaps) if gaps else None,
               "holdout_planned": len(plan["holdout_order"]), "holdout_recorded": len(holdout), "holdout": holdout_rows,
               "holdout_verified": sum(r["valid"] and not r["infra_invalid"] for r in holdout),
               "holdout_infra_invalid": sum(r["infra_invalid"] for r in holdout),
               "complete": stop is None and len(acquisitions) == len(plan["acquisition_order"]) and len(pairs)*2 == len(order) and len(holdout) == len(plan["holdout_order"]),
               "evidence_available": bool(pairs), "stop": stop, "finished_utc": datetime.now(timezone.utc).isoformat(), **campaign.totals()}
    write(output / "summary.json", summary)
    return summary


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["prepare", "run"])
    p.add_argument("--plan", required=True, type=Path)
    p.add_argument("--commit", required=True)
    p.add_argument("--output", type=Path)
    p.add_argument("--probe-receipt", type=Path)
    p.add_argument("--smoke-receipt", type=Path)
    p.add_argument("--prior-campaign", type=Path)
    accounting = p.add_mutually_exclusive_group()
    accounting.add_argument("--reconciled-charge-usd")
    accounting.add_argument("--carry-prior-reservation", action="store_true")
    p.add_argument("--max-usd")
    p.add_argument("--live", action="store_true")
    p.add_argument("--confirm-credit-only", action="store_true")
    args = p.parse_args()
    live_args = (args.output, args.probe_receipt, args.smoke_receipt, args.prior_campaign, args.reconciled_charge_usd is not None or args.carry_prior_reservation,
                 args.max_usd, args.live, args.confirm_credit_only)
    try:
        if args.phase == "prepare":
            if any(live_args):
                p.error("prepare does not accept live arguments")
            plan = prepare(args.plan, args.commit)
            print(canonical({"status": "frozen", "acquisitions": len(plan["acquisition_order"]),
                             "maximum_matched_trials": len(plan["evaluation_order"]), "holdout_trials": len(plan["holdout_order"]), "inference_calls": 0}))
            return 0
        if not all(live_args):
            p.error("run requires explicit live/credit-only, prior accounting, cap, output and both receipts")
        cap = cap_value(args.max_usd)
        require(cap >= RESERVATION and not args.output.exists() and not (args.plan / "replication-started.json").exists(), "CAMPAIGN_PREFLIGHT_BLOCKED")
        prior = accounting_admission(args.prior_campaign, args.reconciled_charge_usd, carry_reservation=args.carry_prior_reservation)
        plan = validate_plan(args.plan, args.commit)
        receipt = validate_smoke_receipt(args.smoke_receipt, args.probe_receipt)
        provider = SubQ(os.getenv("SUBQ_API_KEY", ""))
        require(provider.discover()["status"] == "available", "MODEL_NOT_LISTED")
        result = run_campaign(args.plan, args.output, plan, receipt, prior, cap, provider.complete)
        print(canonical({"report": str(args.output / "summary.json"), **result}))
        return 0 if result["complete"] else 2
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error, ProviderError) as exc:
        print(canonical({"status": "blocked", "error": str(exc) if isinstance(exc, ProviderError) else "LOCAL_REPLICATION_FAILURE"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
