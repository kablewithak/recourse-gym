"""Offline G4.8 comparator, schedule, treatment and meter qualification."""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

from .continuation import receipt_totals
from .discovery_execution import (admit_candidates, builder, deterministic_comparison,
                                  evaluate, schedule, summarize, load)
from .discovery_policy import choose
from .experience import Campaign
from .experience_qualification import response
from .provider import RESERVATION, ProviderError, canonical, strict_json
from .study import file_hash, write
from .trusted import snapshot_digest


class Fixture:
    """Fake responses derived from public history; forced failures are test fixtures."""
    def __init__(self):
        self.count = 0
        self.slot = None
        self.calls = []
        self.force_failure = self.inject_correction = False

    def begin(self, slot, *, force_failure=False, inject_correction=False):
        self.slot = slot
        self.calls = []
        self.force_failure = force_failure
        self.inject_correction = inject_correction

    def __call__(self, payload):
        self.count += 1
        public = strict_json(payload["messages"][1]["content"])
        history = public["history"]
        if isinstance(history, dict):
            history = [history[str(i+1)] for i in range(len(history))]
        normal = builder(self.slot["case"], self.slot["arm"])(history, None)
        normal_public = strict_json(normal[1]["content"])
        correction = len(self.calls) == 1 and self.inject_correction
        if correction:
            assert public["instruction"].startswith(normal_public["instruction"] + "\n")
            assert "did not contain exactly one function call" in public["instruction"]
            assert {k:v for k,v in public.items() if k != "instruction"} == {
                k:v for k,v in normal_public.items() if k != "instruction"}
            assert payload["messages"][0] == normal[0]
        else:
            assert payload["messages"] == normal
        self.calls.append(payload)
        if self.inject_correction and len(self.calls) == 1:
            r = response({"name": "get_objective"}, self.count)
            r["choices"][0]["finish_reason"] = "stop"
            r["choices"][0]["message"]["tool_calls"] = []
        else:
            action = {"name": "submit"} if self.force_failure else choose(history)
            r = response(action, self.count)
        r["id"] = f"discovery-fixture-{self.count}"
        return r


def check_receipts(scope, fixture, slot):
    records = [strict_json(line) for line in (scope / "calls.jsonl").read_bytes().splitlines()]
    reserves = [r for r in records if r["type"] == "reserved"]
    expected = [sha256(canonical(p).encode()).hexdigest() for p in fixture.calls]
    return ([r["request_sha256"] for r in reserves] == expected
            and bool(expected) and expected[0] == slot["initial_request_sha256"])


def qualify(qualification: Path, output: Path, commit: str) -> dict:
    rows = admit_candidates(qualification)
    candidate_root = qualification / "candidates"
    output.mkdir(parents=True, exist_ok=False)
    checks = {}
    plan = schedule(rows, commit)
    write(output / "plan.json", plan)
    checks["candidate_archive_admitted"] = len(rows) == 10
    checks["schedule_reproducible_and_balanced"] = (plan == schedule(rows, commit)
        and len(plan["slots"]) == 64
        and Counter((s["case"], s["arm"]) for s in plan["slots"]) ==
        Counter({(case, arm): 2 for case, row in rows.items() for arm in row["initial_requests"]}))
    checks["schedule_keeps_all_assigned_conditions"] = len({(s["case"], s["repetition"], s["arm"]) for s in plan["slots"]}) == 64
    baseline = deterministic_comparison(candidate_root, output / "deterministic", rows)
    checks["public_history_comparator_all_valid"] = len(baseline) == 10 and all(r["valid"] for r in baseline)

    fixture = Fixture()
    campaign = Campaign(Decimal("3"), fixture)
    trials = output / "fixture-campaign"
    trials.mkdir()
    results = []
    metered = []
    for ordinal, slot in enumerate(plan["slots"], 1):
        fail = (slot["case"], slot["repetition"], slot["arm"]) in {
            ("dg-03", 1, "baseline"), ("dg-09", 1, "scaffold")}
        fixture.begin(slot, force_failure=fail)
        result = evaluate(candidate_root, trials, slot, rows[slot["case"]], campaign, ordinal)
        results.append(result)
        metered.append(check_receipts(trials / f"slot-{ordinal:03d}", fixture, slot))
    summary = summarize(plan, results)
    write(trials / "summary.json", {**summary, **campaign.totals(), "fixture_only": True})
    checks["all_fixture_slots_attempted_once"] = len(results) == 64 and summary["recorded"] == 64
    checks["all_metered_payloads_exact"] = all(metered)
    checks["forced_failures_retained"] = summary["verified"] == 62 and summary["infrastructure_invalid"] == 0
    lookup = {(r["case"], r["arm_minus_baseline"]): r for r in summary["contrasts"]}
    checks["rescue_and_harm_scored"] = (lookup["dg-03", "scaffold"]["rescue"] == 1
        and lookup["dg-09", "scaffold"]["harm"] == 1
        and lookup["dg-03", "scaffold"]["difference"] == 0.5
        and lookup["dg-09", "scaffold"]["difference"] == -0.5)
    partial = summarize(plan, results[:1])
    checks["missing_slots_not_scored_as_failures"] = (partial["recorded"] == 1
        and sum(r["unattempted"] for r in partial["outcomes"]) == 63
        and all(r["evaluable_pairs"] == 0 and r["difference"] is None for r in partial["contrasts"]))
    spent, pending, calls, ids = receipt_totals(trials)
    checks["fixture_receipts_reconcile"] = (calls == fixture.count == len(ids)
        and pending == 0 and spent == Decimal(campaign.totals()["estimated_usd"]))

    # Exercise each message representation on a rejected native response, then
    # verify that the exact assigned treatment and evidence survive the correction.
    correction_fixture = Fixture()
    correction_campaign = Campaign(Decimal("3"), correction_fixture)
    correction_root = output / "correction-campaign"
    correction_root.mkdir()
    tested = [("dg-01", "helpful"), ("dg-03", "scaffold"), ("dg-05", "indexed"),
              ("dg-05", "format_control"), ("dg-09", "neutral"), ("dg-09", "baseline")]
    corrected = []
    for i, (case, arm) in enumerate(tested, 1):
        slot = next(s for s in plan["slots"] if s["case"] == case and s["arm"] == arm)
        correction_fixture.begin(slot, inject_correction=True)
        result = evaluate(candidate_root, correction_root, slot, rows[case], correction_campaign, i)
        corrected.append(result["valid"] and result["correction_attempts"] == 1
                         and check_receipts(correction_root / f"slot-{i:03d}", correction_fixture, slot))
    checks["treatment_survives_native_shape_correction"] = all(corrected)

    # Inject transport uncertainty in a fresh scope, without retrying the request.
    error_root = output / "transport-fixture"
    error_root.mkdir()
    attempted = [0]
    def uncertain(_):
        attempted[0] += 1
        raise ProviderError("HTTP_502")
    blocked = Campaign(Decimal("3"), uncertain)
    slot = plan["slots"][0]
    error = evaluate(candidate_root, error_root, slot, rows[slot["case"]], blocked, 1)
    checks["uncertainty_retained_as_invalid"] = (attempted[0] == 1 and error["infra_invalid"]
        and error["status"] == "HTTP_502" and Decimal(error["unresolved_reserved_usd"]) == RESERVATION)
    missing = summarize(plan, [error])
    checks["invalid_pair_excluded_but_assigned"] = (missing["assigned"] == 64
        and missing["recorded"] == 1 and missing["infrastructure_invalid"] == 1
        and missing["evaluable"] == 0 and all(r["difference"] is None for r in missing["contrasts"]))
    checks["original_candidate_evidence_unchanged"] = (all(
        snapshot_digest(candidate_root / case / "checkpoint.sqlite3") == row["checkpoint_digest"]
        for case, row in rows.items()) and len(admit_candidates(qualification)) == 10)
    checks["no_private_reasoning_persisted"] = all(
        "PRIVATE_REASONING_NEVER_PERSIST" not in p.read_text(encoding="utf-8") for p in output.rglob("*.json*"))
    report = {"valid": all(checks.values()), "checks": checks, "commit": commit,
              "schedule_sha256": file_hash(output / "plan.json"), "deterministic_verified": sum(r["valid"] for r in baseline),
              "legacy_reference_verified": 8, "fixture_slots": len(results),
              "fixture_verified": summary["verified"], "correction_fixtures": len(corrected),
              "fixture_calls": fixture.count + correction_fixture.count + attempted[0],
              "live_model_calls": 0, "actual_spend_usd": "0"}
    write(output / "report.json", report)
    return report


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--qualification", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--commit", required=True)
    a = p.parse_args()
    result = qualify(a.qualification, a.output, a.commit)
    print(canonical(result))
    return 0 if result["valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
