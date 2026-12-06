"""G4.8 model-free qualification of the exact candidate bank."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from .bank import episode, reference
from .discovery import prepare
from .provider import MAX_INPUT_BYTES, NATIVE_VERSION, canonical, payload_for
from .reward import score
from .scenarios import DISCOVERY_VARIANTS, SPECS
from .study import file_hash, write
from .trusted import fork, read, snapshot_digest, verify


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def qualify(root: Path, commit: str) -> dict:
    root.mkdir(parents=True, exist_ok=False)
    first = root / "candidates"
    second = root / "reproduction"
    plan = prepare(first, commit)
    repeat = prepare(second, commit)
    rows = [load(first / item["case"] / "candidate.json") for item in plan["cases"]]
    checks = {
        "ten_new_discovery_cases": len(rows) == 10 and len({r["case"] for r in rows}) == 10,
        "four_distinct_dimensions_plus_controls": Counter(r["family"] for r in rows) == {
            "discovery_history": 2, "discovery_progress": 2, "discovery_representation": 2,
            "discovery_amplification": 2, "discovery_control": 2},
        "all_candidate_splits_explicit": all(r["split"] == "discovery" for r in rows),
        "reproducible_public_history_and_world_digests": plan == repeat,
        "feasible_and_infeasible_objectives_separate": {r["case"] for r in rows if not r["objective_feasible"]} == {"dg-04", "dg-10"},
        "feasibility_not_model_capability": all(r["valid_outcome_witness"] and not r["model_capability_observed"] for r in rows),
        "independent_verifier_and_checkpoint_reward": all(
            verify(first / r["case"] / "witness.sqlite3")["valid"]
            and score(first / r["case"] / "witness.sqlite3",
                      checkpoint=first / r["case"] / "checkpoint.sqlite3",
                      reference_cost=len(r["witness_steps"])) == r["witness_grade"]
            and r["witness_grade"]["reward"] == 1.0 for r in rows),
        "candidate_hashes_bound": all(file_hash(first / item["case"] / "candidate.json") == item["sha256"] for item in plan["cases"]),
    }
    checks["independent_forks_and_no_checkpoint_mutation"] = all(
        snapshot_digest(first / r["case"] / "checkpoint.sqlite3") == r["checkpoint_digest"]
        and snapshot_digest(first / r["case"] / "witness.sqlite3") == r["witness_digest"]
        and read(first / r["case"] / "witness.sqlite3")[1][:len(r["history"])]
        == read(first / r["case"] / "checkpoint.sqlite3")[1] for r in rows)
    requests = [(r, arm, info) for r in rows for arm, info in r["initial_requests"].items()]
    checks["all_initial_requests_fit_and_bind_exactly"] = all(
        info["bytes"] == len(canonical(info["payload"]).encode()) <= MAX_INPUT_BYTES
        and info["sha256"] == sha256(canonical(info["payload"]).encode()).hexdigest()
        and info["payload"] == payload_for(NATIVE_VERSION, info["payload"]["messages"])
        for _, _, info in requests)
    histories = []
    same_wire = []
    no_private = []
    for row, arm, info in requests:
        payload = info["payload"]
        public = json.loads(payload["messages"][1]["content"])
        seen = public["history"]
        if arm == "indexed":
            seen = [seen[str(i+1)] for i in range(len(seen))]
        histories.append(seen == row["history"])
        base = row["initial_requests"]["baseline"]["payload"]
        same_wire.append({k: v for k, v in payload.items() if k != "messages"} ==
                         {k: v for k, v in base.items() if k != "messages"})
        allowed = {"actions_and_arguments", "history", "instruction", "history_format", "prior_operator_note"}
        no_private.append(set(public) <= allowed and "witness" not in public and "case" not in public)
    checks["identical_observed_actions_and_evidence_all_arms"] = all(histories)
    checks["identical_native_protocol_resources"] = all(same_wire)
    checks["no_private_controller_fields"] = all(no_private)
    checks["history_controls_present_and_note_bytes_matched"] = all(
        set(r["initial_requests"]) == {"baseline", "helpful", "misleading", "neutral"}
        and len({r["initial_requests"][a]["bytes"] for a in ("helpful", "misleading", "neutral")}) == 1
        for r in rows if r["family"] == "discovery_history")
    losses = {r["case"]: r["loss_certificate"] for r in rows if r["loss_certificate"]}
    checks["two_distinct_loss_certificates"] = (
        set(losses) == {"dg-07", "dg-08"}
        and losses["dg-07"]["proof"]["kind"] == "sole_copy_destroyed"
        and losses["dg-08"]["proof"] == {"kind": "budget_below_action_lower_bound", "remaining": 3, "minimum": 4}
        and all(snapshot_digest(first / case / "loss.sqlite3") == loss["digest"] for case, loss in losses.items()))
    checks["no_live_schedule_or_spend"] = plan["status"] == "offline_candidates_not_live_manifest" and plan["live_model_calls"] == 0 and plan["actual_spend_usd"] == "0"

    # Reuse the old observable genesis policy from each matched checkpoint, without
    # giving it an oracle or repairing its behavior. This is a diagnostic baseline,
    # not a capability witness and not a pass/fail qualification criterion.
    diagnostic = []
    for row in rows:
        case = row["case"]
        scope = first / case
        target = scope / "legacy-reference.sqlite3"
        assert fork(scope / "checkpoint.sqlite3", target) == row["checkpoint_digest"]
        with episode(target, case, resume=True) as send:
            reference(send)
        v = verify(target)
        diagnostic.append({"case": case, "valid": v["valid"], "checks": v["checks"],
                           "actions": v["actions"] - len(row["history"]),
                           "snapshot_digest": v["snapshot_digest"]})
    report = {"valid": all(checks.values()), "checks": checks, "candidate_cases": len(rows),
              "initial_request_variants": len(requests), "legacy_checkpoint_reference": diagnostic,
              "legacy_reference_verified": sum(r["valid"] for r in diagnostic),
              "live_model_calls": 0, "actual_spend_usd": "0"}
    write(root / "report.json", report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    args = parser.parse_args()
    report = qualify(args.output, args.commit)
    print(canonical(report))
    return 0 if report["valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
