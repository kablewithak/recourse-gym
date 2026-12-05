"""Model-free qualification of the holdout-only amendment on actual live archives."""
from __future__ import annotations

import argparse
from decimal import Decimal
from pathlib import Path
import shutil

from .continuation import load, receipt_totals, tree_digest
from .experience_qualification import fail, response
from .holdout_closeout import (LATEST_TREE, MARKER, STARTED_PLAN_TREE, closeout,
                               preserved, validate_holdout)
from .provider import RESERVATION, ProviderError, canonical, strict_json
from .replication_qualification import Fake, holdout_script
from .study import write


class Fixture:
    def __init__(self, held):
        self.fake = Fake({}, held)
        self.count = self.slots = 0

    def __call__(self, payload):
        self.count += 1
        public = strict_json(payload["messages"][1]["content"])
        assert "prior_operator_note" not in public
        if not public["history"]:
            self.slots += 1
            if self.slots == 2:
                return response({"name": "submit"}, self.count)
        result = self.fake(payload)
        result["id"] = f"holdout-closeout-fixture-{self.count}"
        return result


def qualify(plan_root, original, latest, oq, cq, output):
    plan, setup, old = validate_holdout(plan_root, original, latest, oq, cq)
    output.mkdir(parents=True, exist_ok=False)
    checks = {}
    old_spent, old_pending, old_calls, old_ids = receipt_totals(latest)
    checks["exact_archive_and_frozen_source_admission"] = tree_digest(latest) == LATEST_TREE and tree_digest(plan_root) == STARTED_PLAN_TREE
    checks["remaining_order"] = plan["holdout_order"][13:] == [
        {"case": "19", "repetition": 3}, {"case": "22", "repetition": 3},
        {"case": "20", "repetition": 3}, {"case": "24", "repetition": 2},
        {"case": "21", "repetition": 2}]
    refs = output / "fixture-scripts"
    refs.mkdir()
    held = {c: holdout_script(refs, c) for c in sorted({s["case"] for s in plan["holdout_order"][13:]})}
    fixture = Fixture(held)
    out = output / "fixture-campaign"
    def run(path, request, cap=Decimal("3"), plan_path=plan_root):
        return closeout(plan_path, latest, path, plan, setup, old, cap, request, live=False)
    result = run(out, fixture)
    new_rows = [load(out / f"holdout-{i:02d}" / "result.json") for i in range(14, 19)]
    checks["only_five_new_slots"] = (result["schedule_exhausted"] and result["holdout_recorded"] == 18
        and fixture.slots == 5 and all(r["ordinal"] == i and r["case"] == item["case"]
        and r["repetition"] == item["repetition"] for i, (item, r) in enumerate(zip(plan["holdout_order"][13:], new_rows), 14)))
    checks["valid_and_invalid_outcomes_retained"] = [r["valid"] for r in new_rows] == [True, False, True, True, True] and not any(r["infra_invalid"] for r in new_rows)
    checks["old_results_byte_identical"] = preserved(latest, out, renamed_summary="previous-summary.json")
    checks["matched_results_not_recomputed_as_new_trials"] = result["matched_pairs"] == 22 and result["trials_recorded"] == 48 and result["acquisitions_recorded"] == 12 and not result["complete"]
    spent, pending, calls, ids = receipt_totals(out)
    checks["aggregate_accounting"] = (result["accounting_reconciled"] and calls == old_calls+fixture.count
        and old_ids.issubset(ids) and len(ids) == len(old_ids)+fixture.count
        and pending == old_pending and spent > old_spent
        and Decimal(result["total_exposure_usd"]) == spent+pending+RESERVATION <= Decimal("3"))
    checks["old_invalid_slot_preserved"] = result["holdout_infra_invalid"] == 1 and load(out / "holdout-13" / "result.json") == old[-1]
    checks["no_missing_on_exhaustion"] = not result["holdout_unattempted_ordinals"] and not result["holdout_incomplete_ordinals"]
    checks["no_existing_output_replay"] = fail(lambda: run(out, fixture), "OUTPUT_ALREADY_EXISTS")
    checks["cap_blocks_before_dispatch"] = fail(lambda: run(output / "budget-stop", fixture, Decimal("2.70")), "CAMPAIGN_RESERVATION_LIMIT") and not (output / "budget-stop").exists()

    for error in ("HTTP_502", "HTTP_401", "TRANSPORT_UNCERTAIN"):
        n = [0]
        def broken(_):
            n[0] += 1
            raise ProviderError(error)
        stopped = run(output / error.lower(), broken)
        expected = "CAMPAIGN_RESERVATION_LIMIT" if error == "HTTP_502" else "HOLDOUT_INFRA_STOP"
        checks["stop_"+error] = (n[0] == 1 and stopped["stop"] == expected and stopped["accounting_reconciled"]
            and stopped["holdout_recorded"] == 14 and stopped["holdout_new_infra_invalid_ordinals"] == [14]
            and stopped["holdout_unattempted_ordinals"] == [15,16,17,18]
            and Decimal(stopped["unresolved_reserved_usd"]) == old_pending+RESERVATION)

    def duplicate(_):
        r = response({"name": "get_objective"}, 1)
        r["id"] = sorted(old_ids)[0]
        return r
    stopped = run(output / "duplicate-stop", duplicate)
    checks["cross_scope_duplicate_stops"] = (stopped["stop"] == "DUPLICATE_RESPONSE_ID" and not stopped["accounting_reconciled"]
        and stopped["holdout_recorded"] == 14 and stopped["holdout_unattempted_ordinals"] == [15,16,17,18]
        and stopped["calls_reserved"] == old_calls+1)
    copied = output / "marker-test-plan"
    shutil.copytree(plan_root, copied)
    write(copied / MARKER, {"fixture": True})
    checks["one_shot_marker_blocks_new_output"] = fail(lambda: run(output / "marker-stop", fixture, plan_path=copied), "HOLDOUT_CLOSEOUT_ALREADY_STARTED")
    checks["one_shot_marker_blocks_admission"] = fail(lambda: validate_holdout(copied, original, latest, oq, cq), "HOLDOUT_CLOSEOUT_ALREADY_STARTED")
    checks["original_archives_unchanged"] = tree_digest(latest) == LATEST_TREE and tree_digest(plan_root) == STARTED_PLAN_TREE
    checks["no_raw_private_reasoning"] = all("PRIVATE_REASONING_NEVER_PERSIST" not in p.read_text(encoding="utf-8") for p in output.rglob("*.json*"))
    report = {"valid": all(checks.values()), "checks": checks, "offline_new_holdouts": len(new_rows),
              "fixture_calls_main": fixture.count, "live_model_calls": 0, "actual_spend_usd": "0"}
    write(output / "report.json", report)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "original", "latest", "original-qualification", "continuation-qualification", "output"):
        p.add_argument("--"+name, type=Path, required=True)
    a = p.parse_args()
    report = qualify(a.plan, a.original, a.latest, a.original_qualification, a.continuation_qualification, a.output)
    print(canonical(report))
    return 0 if report["valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
