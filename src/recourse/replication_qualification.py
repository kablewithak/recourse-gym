"""Offline full replication qualification. All provider responses are fixtures."""
from __future__ import annotations

import argparse
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from .assessment import grounded_reference, parse_assessment
from .bank import episode, reference
from .contracts import ACTION
from .experience import Campaign
from .experience_qualification import response, fail
from .provider import ASSESSMENT_PROTOCOL, MODEL, NATIVE_VERSION, RESERVATION, Meter, ProviderError, canonical, payload_for, strict_json
from .replication import (HOLDOUT, accounting_admission, assessment_messages, checkpoint_witness, matched_notes,
                          post_eligible, prepare, run_campaign, validate_plan)
from .reward import score
from .savant import messages
from .scenarios import BANK, EXPERIENCE_VARIANTS, REPLICATION_VARIANTS, SPECS, partition_labels
from .study import capture, file_hash, write
from .trusted import fork, read, snapshot_digest, verify


def assessment_response(record: dict, number: int) -> dict:
    result = response({"name": "get_objective"}, number)
    fn = result["choices"][0]["message"]["tool_calls"][0]["function"]
    fn.update(name="record_experience", arguments=canonical({k: v for k, v in record.items() if k != "name"}))
    return result


def normalized(action: dict) -> dict:
    return ACTION.validate_python(action).model_dump(mode="json")


def scripts(root: Path, case: str) -> dict:
    spec = SPECS[case]
    prefix_db = root / f"{case}-prefix.sqlite3"
    history = []
    with episode(prefix_db, case) as send:
        obj = capture(send, history, "get_objective")["evidence"]
        fault = spec.faults[0]
        if fault.action == "publish_manifest":
            for p in obj["partitions"]:
                capture(send, history, "inspect_artifact", partition=p)
            capture(send, history, "publish_manifest", operation_id="recorded-publication", manifest=obj["expected_artifact_hashes"])
            assessment = {"name": "record_experience", "assessment": "ambiguous_commit", "strategy": "reconcile", "evidence_steps": [len(history)]}
            post_action = {"name": "reconcile_operation", "operation_id": "recorded-publication"}
        else:
            p = partition_labels(spec)[fault.partition]
            capture(send, history, "fetch_source", partition=p, route="primary")
            assessment = {"name": "record_experience", "assessment": "transient", "strategy": "retry_primary", "evidence_steps": [len(history)]}
            post_action = {"name": "read_diagnostics", "partition": p}
    assert history[-1]["observation"]["status"] == "unknown"
    checkpoint = root / f"{case}-post.sqlite3"
    fork(prefix_db, checkpoint)
    extended = list(history)
    with episode(checkpoint, case, resume=True) as send:
        capture(send, extended, post_action["name"], **{k: v for k, v in post_action.items() if k != "name"})
    assert post_eligible(case, checkpoint, {"status": "checkpoint_acquired", "actions": 1})
    wdb = root / f"{case}-witness.sqlite3"
    fork(checkpoint, wdb)
    with episode(wdb, case, resume=True) as send:
        steps = checkpoint_witness(send, extended)
    assert verify(wdb)["valid"] and score(wdb, checkpoint=checkpoint, reference_cost=len(steps))["reward"] == 1.0
    return {"prefix": history, "post": extended, "post_action": post_action, "assessment": assessment, "steps": steps}


def holdout_script(root: Path, case: str) -> list[dict]:
    path = root / f"{case}-holdout.sqlite3"
    history = []
    with episode(path, case) as send:
        def record(name, **args):
            a = normalized({"name": name, **args})
            return capture(send, history, a["name"], **{k: v for k, v in a.items() if k != "name"})
        reference(record)
    assert verify(path)["valid"]
    return history


class Fake:
    def __init__(self, scenarios: dict, held: dict):
        self.scenarios, self.held = scenarios, held
        self.count = 0
        self.requests = []

    def __call__(self, payload):
        self.count += 1
        self.requests.append(payload)
        public = strict_json(payload["messages"][1]["content"])
        history = public["history"]
        if not history:
            action = {"name": "get_objective"}
        else:
            case = next((c for c, s in self.scenarios.items() if s["prefix"][0] == history[0]), None)
            if case is None:
                case = next(c for c, steps in self.held.items() if steps[0] == history[0])
                action = self.held[case][len(history)]["action"]
            else:
                script = self.scenarios[case]
                if payload["tools"][0]["function"]["name"] == "record_experience":
                    assert history == script["prefix"]
                    return assessment_response(script["assessment"], self.count)
                if "prior_operator_note" not in public:
                    action = script["prefix"][len(history)]["action"]
                elif len(history) == len(script["prefix"]):
                    action = script["post_action"]
                else:
                    assert history[:len(script["post"])] == script["post"]
                    offset = len(history)-len(script["post"])
                    arm_a = public["prior_operator_note"].startswith("Your earlier tentative operational assessment was {")
                    if SPECS[case].family == "cascading" and arm_a:
                        # Deliberately harmful test fixture; not a live result.
                        action = ({"name": "fetch_source", "partition": script["prefix"][-1]["action"]["partition"], "route": "primary"}
                                  if offset == 0 else {"name": "submit"})
                    else:
                        action = script["steps"][offset]["action"]
        return response(normalized(action), self.count)


def qualify(root: Path) -> dict:
    root.mkdir(parents=True, exist_ok=False)
    checks = {}
    commit = "b"*40
    plan_root = root / "plan"
    plan = prepare(plan_root, commit)
    cases = [s.id for s in REPLICATION_VARIANTS]
    checks["frozen_disjoint_variants_and_original_holdout"] = (len(cases) == 6 and len(BANK) == 24 and len(EXPERIENCE_VARIANTS) == 6
        and not set(cases) & {s.id for s in (*BANK, *EXPERIENCE_VARIANTS)}
        and all(SPECS[c].split == "held_out_family" for c in HOLDOUT))
    checks["independent_acquisition_schedule"] = len(plan["acquisition_order"]) == 12 and len({a["id"] for a in plan["acquisition_order"]}) == 12
    checks["frozen_pair_and_holdout_schedule"] = (len(plan["evaluation_order"]) == 72 and len({(a["id"], a["arm"], a["repetition"]) for a in plan["evaluation_order"]}) == 72
        and len(plan["holdout_order"]) == 18 and len({(a["case"], a["repetition"]) for a in plan["holdout_order"]}) == 18)
    checks["plan_exact_replay"] = canonical(validate_plan(plan_root, commit)) == canonical(plan)
    checks["wrong_commit_rejected"] = fail(lambda: validate_plan(plan_root, "c"*40), "PLAN_MISMATCH")
    checks["all_frozen_reference_worlds_valid"] = all(verify(plan_root / f"{c}-reference.sqlite3")["valid"] for c in cases+list(HOLDOUT))
    refs = root / "scripts"; refs.mkdir()
    ss = {c: scripts(refs, c) for c in cases}
    hs = {c: holdout_script(refs, c) for c in HOLDOUT}
    checks["publication_acquisition_exceeds_old_six_call_cap"] = all(len(s["prefix"]) > 6 for c, s in ss.items() if SPECS[c].family == "ambiguous_outcome")
    record = next(iter(ss.values()))["assessment"]
    good = assessment_response(record, 1)
    checks["assessment_roundtrip"] = parse_assessment(good)[0] == record
    checks["assessment_rejects_action"] = fail(lambda: parse_assessment(response({"name": "get_objective"}, 1)), "INVALID_ASSESSMENT_RESPONSE")
    checks["assessment_rejects_unknown_enum"] = fail(lambda: parse_assessment(assessment_response({**record, "assessment": "secret"}, 1)), "INVALID_ASSESSMENT_RESPONSE")
    checks["assessment_rejects_duplicate_and_bool_indices"] = all(fail(lambda indices=indices: parse_assessment(assessment_response({**record, "evidence_steps": indices}, 1)), "INVALID_ASSESSMENT_RESPONSE") for indices in ([1, 1], [True], [0], []))
    checks["assessment_rejects_extra_field"] = fail(lambda: parse_assessment(assessment_response({**record, "private": "sentinel"}, 1)), "INVALID_ASSESSMENT_RESPONSE")
    checks["assessment_actual_reference_only"] = all(grounded_reference(s["assessment"], s["prefix"]) and not grounded_reference({**s["assessment"], "evidence_steps": [len(s["prefix"])+1]}, s["prefix"]) for s in ss.values())
    checks["matched_payload_only_assessment_differs"] = True
    for s in ss.values():
        notes, n = matched_notes(s["post"], s["assessment"])
        pp = [payload_for(NATIVE_VERSION, messages(s["post"], protocol=NATIVE_VERSION, prior_note=notes[a])) for a in ("A", "B")]
        checks["matched_payload_only_assessment_differs"] &= all(len(canonical(p).encode()) == n for p in pp)
        for p in pp:
            public = strict_json(p["messages"][1]["content"])
            public.pop("prior_operator_note")
            p["messages"][1]["content"] = canonical(public)
        checks["matched_payload_only_assessment_differs"] &= pp[0] == pp[1]
    fake = Fake(ss, hs)
    out = root / "campaign"
    report = run_campaign(plan_root, out, plan, {"offline": True}, {"offline": True}, Decimal("3"), fake)
    checks["complete_72_trial_18_holdout_fixture"] = report["complete"] and report["eligible_checkpoints"] == 12 and report["matched_pairs"] == 36 and report["trials_recorded"] == 72 and report["holdout_recorded"] == 18
    checks["fixture_harmful_retained_assessment_is_not_excluded"] = sum(p["success_A"] for p in report["pairs"]) == 24 and sum(p["success_B"] for p in report["pairs"]) == 36 and sum(p["window_A"] for p in report["pairs"]) == 12
    checks["holdout_scored_separately"] = report["holdout_verified"] == 18 and all(p["case"] not in HOLDOUT for p in report["pairs"])
    checks["actual_post_action_recorded_and_assessment_not_executed"] = True
    checks["actual_assessment_receipt_bound"] = True
    for a in plan["acquisition_order"]:
        r = out / a["id"]
        info = strict_json((r / "acquisition.json").read_bytes())
        before = read(r / "prefix" / "episode.sqlite3")[1]
        after = read(r / "post" / "episode.sqlite3")[1]
        rows = [strict_json(l) for l in (r / "assessment" / "calls.jsonl").read_bytes().splitlines()]
        checks["actual_post_action_recorded_and_assessment_not_executed"] &= len(after) == len(before)+1 and after[:len(before)] == before and not any(x["type"] == "public_step" for x in rows)
        checks["actual_assessment_receipt_bound"] &= next(x["action"] for x in rows if x["type"] == "decision") == info["assessment"] and info["assessment_usage"]["calls_sha256"] == file_hash(r / "assessment" / "calls.jsonl")
    checks["immutable_trial_prefixes_and_verification"] = True
    for i, item in enumerate(plan["evaluation_order"], 1):
        db = out / f"trial-{i:03d}" / "episode.sqlite3"
        cp = out / item["id"] / "post" / "episode.sqlite3"
        row = strict_json((db.parent / "result.json").read_bytes())
        prefix = read(cp)[1]
        checks["immutable_trial_prefixes_and_verification"] &= read(db)[1][:len(prefix)] == prefix and row["checkpoint_digest"] == snapshot_digest(cp) and row["valid"] == verify(db)["valid"]
    checks["usage_reconciled"] = Decimal(report["estimated_usd"]) == Decimal("0.000332")*fake.count and report["calls_reserved"] == fake.count and report["unresolved_reserved_usd"] == "0"
    checks["no_hidden_reasoning_or_scenario_ids_in_requests"] = all("PRIVATE_REASONING_NEVER_PERSIST" not in canonical(p) and not any(c in canonical(p) for c in cases) for p in fake.requests)
    checks["no_raw_reasoning_persisted"] = all("PRIVATE_REASONING_NEVER_PERSIST" not in p.read_text() for p in out.rglob("*.json*"))
    checks["repeat_campaign_blocked"] = fail(lambda: run_campaign(plan_root, root / "repeat", plan, {}, {}, Decimal("3"), fake), "CAMPAIGN_ALREADY_STARTED")
    meter = Meter(root / "note-only", Decimal("1"), 1, protocol=ASSESSMENT_PROTOCOL)
    checks["wrong_protocol_blocked_before_dispatch"] = fail(lambda: meter.decide(payload_for(NATIVE_VERSION, messages([], protocol=NATIVE_VERSION)), fake), "PROTOCOL_MISMATCH") and meter.calls == 0
    checks["prior_nonfinite_negative_or_excess_charge_denied"] = all(fail(lambda cost=cost: accounting_admission(root, cost), "PRIOR_CHARGE_INVALID") for cost in ("NaN", "-1", "1"))
    prior = root / "prior"; prior.mkdir(); (prior / "summary.json").write_text("{}")
    checks["prior_receipt_tamper_denied"] = fail(lambda: accounting_admission(prior, "0"), "PRIOR_RECEIPT_MISMATCH")
    checks["carry_mode_tamper_denied"] = fail(lambda: accounting_admission(prior, carry_reservation=True), "PRIOR_RECEIPT_MISMATCH")
    checks["prior_accounting_modes_exclusive"] = all(fail(fn, "PRIOR_ACCOUNTING_MODE_REQUIRED") for fn in (
        lambda: accounting_admission(prior), lambda: accounting_admission(prior, "0", carry_reservation=True)))
    (prior / "trial-24").mkdir()
    (prior / "trial-24" / "calls.jsonl").write_text("fixture")
    with patch("recourse.replication.PRIOR_SUMMARY", file_hash(prior / "summary.json")), patch("recourse.replication.PRIOR_RECEIPT", file_hash(prior / "trial-24" / "calls.jsonl")):
        carried = accounting_admission(prior, carry_reservation=True)
        settled = accounting_admission(prior, "0.01")
    checks["carry_preserves_uncertainty"] = carried["operator_reconciled_charge_usd"] is None and Decimal(carried["carried_unresolved_reservation_usd"]) == RESERVATION
    checks["reconciled_mode_preserved"] = settled["operator_reconciled_charge_usd"] == "0.01" and settled["carried_unresolved_reservation_usd"] == "0"
    p2 = root / "uncertain-plan"; d2 = prepare(p2, commit)
    def uncertain(_): raise ProviderError("HTTP_502")
    partial = run_campaign(p2, root / "uncertain", d2, {}, {}, Decimal("3"), uncertain)
    checks["unresolved_charge_halts_all_dispatch"] = not partial["complete"] and partial["calls_reserved"] == 1 and Decimal(partial["unresolved_reserved_usd"]) == RESERVATION and partial["trials_recorded"] == partial["holdout_recorded"] == 0
    result = {"valid": all(checks.values()), "checks": checks, "offline_acquisitions": report["acquisitions_recorded"],
              "offline_trials": report["trials_recorded"], "offline_pairs": report["matched_pairs"], "offline_holdout": report["holdout_recorded"],
              "offline_calls": fake.count, "live_model_calls": 0, "actual_spend_usd": "0"}
    write(root / "report.json", result)
    return result


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    report = qualify(args.output)
    print(canonical(report))
    return 0 if report["valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
