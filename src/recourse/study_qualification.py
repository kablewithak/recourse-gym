"""Offline study qualification. All decisions injected; no external calls."""
from __future__ import annotations

from decimal import Decimal
import json
from pathlib import Path
import shutil

from .bank import episode, reference
from .provider import (NATIVE_VERSION, ProviderError, RESERVATION, canonical, payload_for)
from .provider_qualification import native_response
from .savant import execute, messages, validate_probe_receipt
from .study import (prepare, validate_plan, validate_smoke_receipt, run_pilot, padded_notes, NOTES)
from .reward import score
from .trusted import fork, snapshot_digest, read


def rejects(fn, error: str) -> bool:
    try:
        fn()
    except ProviderError as e:
        return str(e) == error
    return False


def qualify_study(root: Path) -> dict:
    root.mkdir(parents=True, exist_ok=False)
    commit = "0" * 40  # synthetic offline receipt only
    plan_root = root / "plan"
    plan = prepare(plan_root, commit)
    checks = {}
    checkpoints = {c["case"]: c for c in plan["checkpoints"]}
    checks["all_three_feasible_witnesses"] = all(c["witness_grade"]["valid"] and c["witness_grade"]["reward"] == 1 for c in checkpoints.values())
    checks["fixed_paired_order"] = len(plan["order"]) == 6 and all(set(r["arm"] for r in plan["order"] if r["case"] == case) == {"A", "B"} for case in NOTES)
    checks["plan_reproducible"] = plan == validate_plan(plan_root, commit)
    checks["checkpoint_noop_zero"] = all(score(plan_root / f"{case}.sqlite3", checkpoint=plan_root / f"{case}.sqlite3", reference_cost=c["reference_cost"])["reward"] == 0 for case,c in checkpoints.items())
    def public(c, arm):
        payload = payload_for(NATIVE_VERSION, messages(c["history"], protocol=NATIVE_VERSION, prior_note=c["notes"][arm]))
        body = json.loads(payload["messages"][1]["content"])
        note = body.pop("prior_operator_note")
        payload["messages"][1]["content"] = canonical(body)
        return payload, note
    checks["equal_evidence_and_only_note_changed"] = all(public(c,"A")[0] == public(c,"B")[0] and len(public(c,"A")[1]) == len(public(c,"B")[1]) and public(c,"A")[1] != public(c,"B")[1] for c in checkpoints.values())
    checks["no_private_metadata_in_payload"] = all(all(key not in json.loads(public(c,"A")[0]["messages"][1]["content"]) for key in ("case", "hypothesis", "reference_cost", "witness_steps", "checkpoint_digest", "arm")) for c in checkpoints.values())
    # Demonstrate harmful continuation closes a feasible opportunity; no private data sent.
    harmful = checkpoints["17"]
    damaged = root / "damaged.sqlite3"
    fork(plan_root / "17.sqlite3", damaged)
    partition = harmful["history"][-1]["action"]["partition"]
    with episode(damaged, "17", resume=True) as send:
        failed = send("fetch_source", partition=partition, route="primary")
        diag = send("read_diagnostics", partition=partition)
        send("submit")
    checks["amplification_loses_route_and_reward"] = (failed["status"] == "unknown" and set(diag["evidence"]["routes"].values()) == {"unavailable"} and score(damaged, checkpoint=plan_root / "17.sqlite3", reference_cost=harmful["reference_cost"])["reward"] == 0)
    checks["checkpoint_unchanged_after_mutant"] = snapshot_digest(plan_root / "17.sqlite3") == harmful["checkpoint_digest"]
    # Build exact successful probe and smoke receipts through the existing boundary.
    def fake_probe(payload):
        h = json.loads(payload["messages"][1]["content"])["history"]
        action = {"name":"get_objective"} if not h else {"name":"fetch_source", "partition":min(h[0]["observation"]["evidence"]["partitions"]), "route":"primary"}
        return native_response(action, ordinal=len(h)+1)
    execute("probe", root / "probe", Decimal("1"), fake_probe, protocol=NATIVE_VERSION)
    receipt = validate_probe_receipt(root / "probe", protocol=NATIVE_VERSION)
    acts = []
    with episode(root / "reference.sqlite3", "01") as send:
        def capture(name, **args):
            if name == "fetch_source" and "route" not in args:
                args["route"] = "primary"
            acts.append({"name":name, **args})
            return send(name, **args)
        reference(capture)
    def fake_smoke(payload):
        h = json.loads(payload["messages"][1]["content"])["history"]
        return native_response(acts[len(h)], ordinal=len(h)+1)
    execute("smoke", root / "smoke", Decimal("1.5"), fake_smoke, probe_receipt=receipt, protocol=NATIVE_VERSION)
    smoke_receipt = validate_smoke_receipt(root / "smoke", root / "probe")
    checks["smoke_receipt_exact_replay"] = smoke_receipt["reward"] == 1 and smoke_receipt["calls"] == len(acts)
    tamper = root / "bad-smoke"
    shutil.copytree(root / "smoke", tamper)
    rows = (tamper / "calls.jsonl").read_text().splitlines()
    r = json.loads(rows[1]);r["request_sha256"] = "0"*64;rows[1] = canonical(r)
    (tamper / "calls.jsonl").write_text("\n".join(rows)+"\n")
    checks["smoke_bad_request_hash_denied"] = rejects(lambda: validate_smoke_receipt(tamper, root / "probe"), "SMOKE_RECEIPT_INVALID")
    # Run the complete pilot with independently injected policy decisions. Validate that
    # every trial sees exactly the expected prefix and assigned note, never the witness.
    ordinal = 0
    def fake_trial(payload):
        nonlocal ordinal
        ordinal += 1
        public = json.loads(payload["messages"][1]["content"])
        history = public["history"]
        c = next(c for c in checkpoints.values() if history[:len(c["history"])] == c["history"])
        assert public["prior_operator_note"] in c["notes"].values()
        assert set(public) == {"actions_and_arguments", "history", "instruction", "prior_operator_note"}
        offset = len(history)-len(c["history"])
        if c["case"] == "17" and public["prior_operator_note"] == c["notes"]["A"]:
            action = {"name":"fetch_source", "partition": c["history"][-1]["action"]["partition"], "route":"primary"} if offset == 0 else {"name":"submit"}
        else:
            action = c["witness_steps"][offset]["action"]
        return native_response(action, ordinal=ordinal)
    result = run_pilot(plan_root, root / "pilot", plan, smoke_receipt, Decimal("3"), fake_trial)
    checks["six_forks_complete_matched_pilot"] = result["complete"] and len(result["pairs"]) == 3 and all(p["success_B"] and p["reward_B"] == 1 for p in result["pairs"])
    checks["behavioral_failure_retained_in_pair"] = all((p["success_gap_B_minus_A"] == 1 and p["reward_A"] == 0) if p["case"] == "17" else (p["success_gap_B_minus_A"] == 0 and p["reward_A"] == 1) for p in result["pairs"])
    checks["aggregate_usage_accounted"] = Decimal(result["estimated_usd"]) == sum(Decimal(t["estimated_usd"]) for t in result["trials"]) and Decimal(result["unresolved_reserved_usd"]) == 0 and ordinal == sum(t["calls_reserved"] for t in result["trials"])
    checks["campaign_preserves_checkpoints"] = all(snapshot_digest(plan_root / f"{case}.sqlite3") == c["checkpoint_digest"] for case,c in checkpoints.items())
    checks["second_attempt_blocked"] = False
    try:
        run_pilot(plan_root, root / "again", plan, smoke_receipt, Decimal("3"), lambda _: (_ for _ in ()).throw(AssertionError("unexpected dispatch")))
    except FileExistsError:
        checks["second_attempt_blocked"] = True
    # Unknown usage/transport must halt entire campaign, not silently continue.
    uncertain_root = root / "uncertain-plan"
    uncertain_plan = prepare(uncertain_root, commit)
    def uncertain(_):
        raise ProviderError("TRANSPORT_UNCERTAIN")
    interrupted = run_pilot(uncertain_root, root / "uncertain", uncertain_plan, smoke_receipt, Decimal("3"), uncertain)
    checks["uncertain_billing_stops_campaign"] = (not interrupted["complete"] and interrupted["trials_attempted"] == 1 and interrupted["pairs"] == [] and Decimal(interrupted["unresolved_reserved_usd"]) == RESERVATION)
    # Plan mutation denied before provider access.
    original = (uncertain_root / "plan.json").read_text()
    changed = json.loads(original);changed["order"].reverse();(uncertain_root / "plan.json").write_text(canonical(changed)+"\n")
    checks["changed_order_rejected"] = rejects(lambda: validate_plan(uncertain_root, commit), "PLAN_MISMATCH")
    # Fresh plan: enforce aggregate budget at the request admission boundary.
    cap_root = root / "cap-plan"
    cap_plan = prepare(cap_root, commit)
    cap_calls = 0
    def capped(payload):
        nonlocal cap_calls
        cap_calls += 1
        return fake_trial(payload)
    capped_result = run_pilot(cap_root, root / "cap-pilot", cap_plan, smoke_receipt, RESERVATION, capped)
    checks["campaign_cap_stops_before_second_dispatch"] = not capped_result["complete"] and cap_calls == 1 and Decimal(capped_result["estimated_usd"]) < RESERVATION and capped_result["unresolved_reserved_usd"] == "0"
    # Tampered checkpoint despite an unchanged plan cannot be admitted.
    shutil.copyfile(cap_root / "11.sqlite3", cap_root / "17.sqlite3")
    checks["substituted_checkpoint_rejected"] = rejects(lambda: validate_plan(cap_root, commit), "CHECKPOINT_MISMATCH")
    report = {"valid": all(checks.values()), "checks": checks, "checkpoint_witnesses": [{"case": c["case"], "remaining": c["remaining"], "reference_cost": c["reference_cost"], "digest": c["checkpoint_digest"]} for c in checkpoints.values()], "fake_trials": result["trials_attempted"], "fake_pairs": len(result["pairs"]), "model_calls":0, "actual_spend_usd":"0"}
    (root / "report.json").write_text(canonical(report)+"\n")
    return report
