"""Offline continuation qualification against the exact reviewed live archive."""
from __future__ import annotations

import argparse
from decimal import Decimal
from pathlib import Path

from .continuation import (CAMPAIGN_TREE, PLAN_TREE, continue_campaign,
                           load, may_continue_502, receipt_totals, tree_digest, validate_reviewed)
from .experience_qualification import fail, response
from .provider import RESERVATION, ProviderError, canonical, strict_json
from .replication import HOLDOUT
from .replication_qualification import Fake, holdout_script, normalized, scripts
from .scenarios import REPLICATION_VARIANTS
from .study import file_hash, write


class Fixture:
    """Replay the original witnesses; acquire new scripted histories only offline."""
    def __init__(self, acquired, scenarios, held):
        self.fake = Fake(scenarios, held)
        self.count = 0
        self.trial_failed = self.holdout_failed = False
        self.histories = [(a["post"]["history"], a["witness_steps"]) for a in acquired if a["eligible"]]
        self.histories.extend((s["post"], s["steps"]) for s in scenarios.values())
        self.histories.sort(key=lambda p: -len(p[0]))

    def __call__(self, payload):
        self.count += 1
        public = strict_json(payload["messages"][1]["content"])
        history = public["history"]
        if self.count == 1:
            raise ProviderError("HTTP_502")  # first new acquisition, never repeated
        if not history and self.trial_failed and not self.holdout_failed:
            self.holdout_failed = True
            raise ProviderError("HTTP_502")  # first holdout, never repeated
        for prefix, steps in self.histories:
            if "prior_operator_note" in public and history[:len(prefix)] == prefix:
                if not self.trial_failed:
                    self.trial_failed = True
                    raise ProviderError("HTTP_502")  # first matched trial, never repeated
                result = response(normalized(steps[len(history)-len(prefix)]["action"]), self.count)
                break
        else:
            result = self.fake(payload)
        # Shared receipt namespace across fixture response branches.
        result["id"] = f"continuation-fixture-{self.count}"
        result["choices"][0]["message"]["tool_calls"][0]["id"] = f"continuation-fixture-tool-{self.count}"
        return result


def qualify(plan_root: Path, original: Path, qualification: Path, output: Path) -> dict:
    plan, setup, acquired = validate_reviewed(plan_root, original, qualification)
    output.mkdir(parents=True, exist_ok=False)
    checks = {}
    old_spent, old_pending, old_calls, old_ids = receipt_totals(original)
    checks["exact_live_archive_and_qualification"] = tree_digest(plan_root) == PLAN_TREE and tree_digest(original) == CAMPAIGN_TREE
    checks["original_accounting_reconciles"] = old_spent == Decimal("0.00662146") and old_pending == RESERVATION and old_calls == 30 and len(old_ids) == 29
    checks["four_eligible_and_one_invalid_preserved"] = len(acquired) == 5 and sum(a["eligible"] for a in acquired) == 4 and acquired[-1]["status"] == "infra_invalid"
    refs = output / "fixture-scripts"; refs.mkdir()
    ss = {s.id: scripts(refs, s.id) for s in REPLICATION_VARIANTS}
    hs = {c: holdout_script(refs, c) for c in HOLDOUT}
    fixture = Fixture(acquired, ss, hs)
    out = output / "fixture-campaign"
    result = continue_campaign(plan_root, original, out, plan, setup, acquired, Decimal("3"), fixture, live=False)
    checks["all_remaining_slots_attempted"] = result["schedule_exhausted"] and result["acquisitions_recorded"] == 12 and result["eligible_checkpoints"] == 10 and result["trials_recorded"] == 60 and result["holdout_recorded"] == 18
    checks["failed_slots_not_replaced"] = result["acquisition_infra_invalid"] == 2 and result["trial_infra_invalid"] == 1 and result["holdout_infra_invalid"] == 1 and result["matched_pairs"] == 29 and not result["complete"]
    checks["frozen_schedule_preserved"] = load(out / "evaluation-manifest.json")["order"] == [t for t in plan["evaluation_order"] if load(out / t["id"] / "acquisition.json")["eligible"]] and all(load(out / f"holdout-{i:02d}" / "result.json")["case"] == t["case"] and load(out / f"holdout-{i:02d}" / "result.json")["repetition"] == t["repetition"] for i,t in enumerate(plan["holdout_order"],1))
    checks["original_slots_byte_identical"] = all(tree_digest(original / a["id"]) == tree_digest(out / a["id"]) for a in acquired) and file_hash(original / "summary.json") == file_hash(out / "original-summary.json")
    checks["original_directories_unchanged"] = tree_digest(plan_root) == PLAN_TREE and tree_digest(original) == CAMPAIGN_TREE
    spent, pending, calls, ids = receipt_totals(out)
    checks["aggregate_accounting_and_no_duplicate_dispatch"] = spent == Decimal(result["estimated_usd"]) and pending == 4*RESERVATION == Decimal(result["unresolved_reserved_usd"]) and calls == old_calls+fixture.count == result["calls_reserved"] and old_ids.issubset(ids) and len(ids) == calls-4
    checks["prior_reservation_not_claimed_as_spend"] = Decimal(result["older_unresolved_usd"]) == RESERVATION and Decimal(result["total_exposure_usd"]) == spent+pending+RESERVATION <= Decimal("3")
    checks["new_502_slots_are_bound_to_receipts"] = len(result["new_infra_invalid_slots"]) == 3 and all(may_continue_502(out / k) for k in result["new_infra_invalid_slots"])
    # An unclassified provider failure must still stop. Never turn it into a retry.
    count = [0]
    def auth_failure(_):
        count[0] += 1
        raise ProviderError("HTTP_401")
    stopped = continue_campaign(plan_root, original, output / "auth-stop", plan, setup, acquired, Decimal("3"), auth_failure, live=False)
    checks["other_infrastructure_errors_still_stop"] = count[0] == 1 and not stopped["schedule_exhausted"] and stopped["stop"] == "ACQUISITION_INFRA_STOP" and stopped["acquisitions_recorded"] == 6
    checks["carry_budget_blocks_before_request"] = fail(lambda: continue_campaign(plan_root, original, output / "budget-stop", plan, setup, acquired, Decimal("1"), auth_failure, live=False), "CAMPAIGN_RESERVATION_LIMIT") and count[0] == 1 and not (output / "budget-stop").exists()
    checks["no_restart_of_existing_output"] = fail(lambda: continue_campaign(plan_root, original, out, plan, setup, acquired, Decimal("3"), fixture, live=False), "OUTPUT_ALREADY_EXISTS")
    checks["fixture_no_raw_reasoning"] = all("PRIVATE_REASONING_NEVER_PERSIST" not in p.read_text(encoding="utf-8") for p in out.rglob("*.json*"))
    report = {"valid": all(checks.values()), "checks": checks, "retained_slots": len(acquired), "offline_new_acquisitions": result["acquisitions_recorded"]-len(acquired), "offline_trials": result["trials_recorded"], "offline_pairs": result["matched_pairs"], "offline_holdout": result["holdout_recorded"], "live_model_calls": 0, "actual_spend_usd": "0"}
    write(output / "report.json", report)
    return report


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--original", type=Path, required=True)
    p.add_argument("--qualification", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    report = qualify(a.plan, a.original, a.qualification, a.output)
    print(canonical(report))
    return 0 if report["valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
