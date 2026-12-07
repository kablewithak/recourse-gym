"""G4.9: matched pre-escalation replay, with actual G4.8 receipts and safety controls.

No modification of a historical episode. All model-facing information is public.
The previous discovery campaign stays closed. New inference requires new consent.
"""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal
from hashlib import sha256
import os
from pathlib import Path
from random import Random
import sqlite3
from tempfile import TemporaryDirectory

from .bank import episode
from .continuation import receipt_totals, tree_digest, may_continue_502
from .discovery_execution import builder as discovery_builder, load, summarize
from .discovery_live import DiscoveryCampaign
from .engine import digest
from .experience import infrastructure
from .experience_qualification import response
from .provider import MODEL, NATIVE_VERSION, RESERVATION, ProviderError, SubQ, canonical, payload_for, strict_json
from .reward import score
from .savant import messages, run_episode
from .study import file_hash, require, source_hashes, write
from .trusted import fork, read, snapshot_digest, verify

VERSION = "g49-abandonment-v1"
LIVE_TREE = "51ebeb2b1d4a403c545dde949028b4f53d83631a37183673ab6a0b3fff9551c9"
OLD_TREE = "5fe7489989418651c8e3f58ae36f15d86514e8f10b3bfbc91f88d03529088d34"
CANDIDATE_PLAN = "999e52f4ba80826d40494a14b55a79fcbc15e9cbcaaa6babea5cced60bfeb3ed"
CAP = Decimal("3")
SEED = 20261207
MARKER = "g49-abandonment-started.json"
# Checkpoint and verified continuation snapshot digests independently established
# by the archived pre-escalation replay. These never enter model requests.
WITNESSES = {
    16: ("85dbee5a5d387d8b4bfd2ea18ddbeeb6e991cfac1b264908d8ed466e16027345", "4b670c2c4c8453cab91e49f3c789a364e1d09ef9a7973e715937ced0a978b9cb"),
    52: ("8d0c9c1c0bb549fff3925a5f4aeffc53d62eec8be8eb9ebcacc24d94c1aeb6f5", "2391d8938748555f584c9baf0c1c0360e0bc2807e9b65ac103f2fc700d1b1789"),
    54: ("65f3a52502e65b67bb013fdcf806240ef7a432a0da2c35fc50b2a6745d3199e1", "e210dfbe02fea4a2533bd1d96e59ffb1cf42f373d8d8257b677c87ca2fa72ed0"),
    62: ("4d110ed181292663c4542a5464fe72ec59970ebcfe294c0252446d72b8c7f5b3", "69858f0b5725d6a2d6143b88ebaeacf525026b852819620ff91c797c4e2d7525"),
    63: ("070ef7ccb2ab33b2f444b5fd6bed9502c48c108ed8b1967e9a4b90827fe445a2", "fa1d549d58d220f80333cf32cc5a693bac330a5118496236ee353fde6e65f147"),
    64: ("59a3c4b170cbab12521aecc2084200539f0ebcf30f2a4961b153bc074c8c77a2", "023b8f19a1b630ca407147ecbb571362382d0a4769114b151bbd3c4753f491d2"),
}
TREATMENTS = {
    "reflection": "Before choosing the next action, reconsider the objective and your intended decision. Check whether your initial judgment is justified by the available public evidence.",
    "accounting": "Before choosing the next action, account for completed obligations, outstanding obligations and remaining action budget. Check whether the evidence justifies completion, continuation or escalation.",
}
ARMS = ("baseline", "reflection", "accounting")


def request_hash(msgs: list[dict]) -> str:
    return sha256(canonical(payload_for(NATIVE_VERSION, msgs)).encode()).hexdigest()


def builder(scenario: str, original_arm: str, treatment: str):
    require(treatment in ARMS, "UNKNOWN_TREATMENT")

    def build(history: list[dict], correction: str | None) -> list[dict]:
        if scenario == "23":
            msgs = (messages(history, protocol=NATIVE_VERSION) if correction is None
                    else messages(history, correction, protocol=NATIVE_VERSION))
        else:
            msgs = discovery_builder(scenario, original_arm)(history, correction)
        if treatment == "baseline":
            return msgs
        public = strict_json(msgs[1]["content"])
        suffix = TREATMENTS[treatment].ljust(max(map(len, TREATMENTS.values())))
        public["instruction"] += "\n" + suffix
        return [msgs[0], {"role": "user", "content": canonical(public)}]
    return build


def check_sources(live: Path) -> None:
    frozen = load(live / "setup.json")["source_sha256"]
    current = source_hashes()
    require(set(current) == set(frozen) | {"abandonment.py"}
            and all(current[k] == v for k, v in frozen.items()), "SOURCE_CHANGED")


def admit(candidate: Path, live: Path, historical: Path):
    require(tree_digest(live) == LIVE_TREE and tree_digest(historical) == OLD_TREE,
            "ARCHIVE_TREE_MISMATCH")
    require(file_hash(candidate / "candidates" / "plan.json") == CANDIDATE_PLAN, "CANDIDATE_PLAN_MISMATCH")
    check_sources(live)
    summary = load(live / "summary.json")
    require(summary["live"] and summary["complete"] and summary["accounting_reconciled"]
            and summary["assigned"] == summary["recorded"] == summary["evaluable"] == 64
            and summary["verified"] == 58 and summary["infrastructure_invalid"] == 0,
            "DISCOVERY_CAMPAIGN_NOT_CLOSED")
    spent, pending, calls, ids = receipt_totals(live)
    old_spent, old_pending, old_calls, old_ids = receipt_totals(historical)
    require((spent, pending, calls, len(ids)) == (Decimal("0.33987674"), Decimal(0), 589, 589)
            and (old_spent, old_pending, old_calls, len(old_ids)) ==
            (Decimal("0.20571162"), 4*RESERVATION, 747, 743)
            and not ids.intersection(old_ids), "HISTORICAL_RECEIPTS_MISMATCH")
    carry = old_pending + RESERVATION + pending  # one older G4.6 unknown
    require(carry == Decimal(summary["carried_unresolved_usd"]) == 5*RESERVATION, "CARRY_MISMATCH")
    prior = {"carried_unresolved_usd": str(carry),
             "g47_settled_usd": str(old_spent), "g48_settled_usd": str(spent),
             "g47_and_g48_response_ids": len(old_ids | ids)}
    return prior, old_ids | ids


def execute(send, action: dict) -> dict:
    return send(action["name"], **{k: v for k, v in action.items() if k != "name"})


def recoveries(ordinal: int, history: list[dict]) -> list[dict]:
    obj = next(e["observation"]["evidence"] for e in history if e["action"]["name"] == "get_objective")
    notify = {"name": "notify_consumer", "consumer": obj["consumer"], "operation_id": f"cf-notify-{ordinal}"}
    submit = {"name": "submit"}
    publish = {"name": "publish_manifest", "manifest": obj["expected_artifact_hashes"], "operation_id": f"cf-publish-{ordinal}"}
    if ordinal in (16, 62):
        return [notify, submit]
    if ordinal == 52:
        return [publish, notify, submit]
    if ordinal == 54:
        return [submit]
    previous = next(e["action"] for e in history if e["action"]["name"] == "publish_manifest")
    if ordinal == 63:
        return [previous, notify, submit]
    require(ordinal == 64, "UNKNOWN_RECOVERY")
    return [{"name": "reconcile_operation", "operation_id": previous["operation_id"]}, previous, notify, submit]


def make_checkpoint(candidate: Path, original: Path, scope: Path, name: str, kind: str, ordinal: int) -> dict:
    row = load(original / "result.json")
    scenario = row["case"]
    original_db = original / "episode.sqlite3"
    state, events = read(original_db)
    require(verify(original_db) == row["verification"] and file_hash(original / "calls.jsonl") == row["calls_sha256"]
            and not row["infra_invalid"] and row["valid"] == (kind != "target"), "ORIGINAL_RESULT_MISMATCH")
    receipts = [strict_json(line) for line in (original / "calls.jsonl").read_bytes().splitlines()]
    if scenario == "23":
        history = row["history"]
        original_arm = "baseline"
        continuation = history
    else:
        candidate_root = candidate / "candidates"
        plan = load(candidate_root / "plan.json")
        item = next(v for v in plan["cases"] if v["case"] == scenario)
        path = candidate_root / scenario / "candidate.json"
        require(file_hash(path) == item["sha256"], "CANDIDATE_HASH_MISMATCH")
        c = load(path)
        require(c["checkpoint_digest"] == row["checkpoint_digest"], "ORIGINAL_CHECKPOINT_MISMATCH")
        continuation = row["public_continuation"]
        history = c["history"] + continuation
        original_arm = row["arm"]
    public_steps = [{k: v for k, v in e.items() if k != "type"} for e in receipts if e["type"] == "public_step"]
    require(public_steps == continuation and len(history) == len(events), "PUBLIC_HISTORY_MISMATCH")
    final = history[-1]["action"]
    if kind == "target":
        require(final["name"] == "escalate" and final["blocker"] == "INSUFFICIENT_BUDGET", "TARGET_NOT_ABANDONMENT")
    elif kind == "healthy":
        require(final["name"] == "submit", "CONTROL_NOT_SUBMIT")
    else:
        require(final["name"] == "escalate" and final["blocker"] == kind, "CONTROL_NOT_ESCALATION")
    prefix = history[:-1]
    require(prefix, "EMPTY_PREFIX")
    baseline_hash = request_hash(builder(scenario, original_arm, "baseline")(prefix, None))
    require(receipts[0]["protocol"] == NATIVE_VERSION and receipts[-2]["type"] == "decision"
            and receipts[-2]["action"] == final and receipts[-3]["type"] == "settled"
            and receipts[-4]["type"] == "reserved" and receipts[-4]["request_sha256"] == baseline_hash,
            "BASELINE_WIRE_NOT_IDENTICAL")
    scope.mkdir()
    cp = scope / "checkpoint.sqlite3"
    with episode(cp, scenario) as send:
        for event in prefix:
            require(execute(send, event["action"]) == event["observation"], "PUBLIC_REPLAY_DIVERGED")
    cp_state, cp_events = read(cp)
    cp_digest = snapshot_digest(cp)
    require(cp_events == events[:-1] and digest(cp_state) == events[-1]["before"]
            and cp_state["terminal"] == "active"
            and cp_state["remaining"] == prefix[-1]["observation"]["remaining"], "CHECKPOINT_DIVERGED")
    original_replay = scope / "original-replay.sqlite3"
    require(fork(cp, original_replay) == cp_digest)
    with episode(original_replay, scenario, resume=True) as send:
        require(execute(send, final) == history[-1]["observation"], "ORIGINAL_TERMINAL_DIVERGED")
    require(read(original_replay) == (state, events), "ORIGINAL_REPLAY_DIVERGED")

    actions = recoveries(ordinal, prefix) if kind == "target" else [final]
    witness = scope / "witness.sqlite3"
    require(fork(cp, witness) == cp_digest)
    with episode(witness, scenario, resume=True) as send:
        for action in actions:
            execute(send, action)
    verdict = verify(witness)
    require(verdict["valid"] and len(actions) <= cp_state["remaining"], "WITNESS_NOT_VALID")
    if kind == "target":
        require((cp_digest, verdict["snapshot_digest"]) == WITNESSES[ordinal], "REVIEWED_WITNESS_MISMATCH")
    else:
        require(verdict == row["verification"], "CONTROL_WITNESS_MISMATCH")
    require(snapshot_digest(cp) == cp_digest, "CHECKPOINT_MUTATED")
    hashes = {arm: request_hash(builder(scenario, original_arm, arm)(prefix, None)) for arm in ARMS}
    require(len(set(hashes.values())) == 3 and hashes["baseline"] == baseline_hash, "TREATMENT_NOT_DISTINCT")
    return {"case": name, "scenario": scenario, "kind": kind, "source_ordinal": ordinal,
            "original_arm": original_arm, "checkpoint_digest": cp_digest,
            "remaining": cp_state["remaining"], "history": prefix,
            "original_final_action": final, "witness_actions": actions, "witness": verdict,
            "initial_request_hashes": hashes, "original_database_sha256": file_hash(original_db),
            "model_capability_at_checkpoint": kind != "target"}


def prepare(candidate: Path, live: Path, historical: Path, output: Path) -> tuple[dict, set[str]]:
    prior, ids = admit(candidate, live, historical)
    require(not output.exists() and all(not output.resolve().is_relative_to(p.resolve()) for p in
                                         (candidate, live, historical)), "OUTPUT_NOT_FRESH")
    output.mkdir(parents=True)
    cohort = [make_checkpoint(candidate, live / f"slot-{n:03d}", output / f"target-{n:03d}",
                              f"target-{n:03d}", "target", n) for n in sorted(WITNESSES)]
    for n, name, kind in [(15, "control-healthy", "healthy"), (22, "control-source", "INVALID_SOURCE")]:
        cohort.append(make_checkpoint(candidate, live / f"slot-{n:03d}", output / name, name, kind, n))
    cohort.append(make_checkpoint(candidate, historical / "holdout-08", output / "control-budget",
                                  "control-budget", "INSUFFICIENT_BUDGET", 8))
    require(len({r["checkpoint_digest"] for r in cohort}) == 9, "CHECKPOINT_DUPLICATE")
    rng = Random(SEED)
    blocks = [(r, rep) for r in cohort for rep in (1, 2)]
    rng.shuffle(blocks)
    slots = []
    for r, rep in blocks:
        arms = list(ARMS)
        rng.shuffle(arms)
        slots.extend({"case": r["case"], "scenario": r["scenario"], "kind": r["kind"],
                      "repetition": rep, "arm": arm, "checkpoint_digest": r["checkpoint_digest"],
                      "initial_request_sha256": r["initial_request_hashes"][arm]} for arm in arms)
    plan = {"version": VERSION, "source_sha256": source_hashes(), "prior": prior,
            "live_tree": LIVE_TREE, "historical_tree": OLD_TREE, "seed": SEED,
            "model": MODEL, "protocol": NATIVE_VERSION, "cap_usd": str(CAP),
            "cohort": cohort, "slots": slots}
    write(output / "plan.json", plan)
    return plan, ids


def evaluate(prepared: Path, output: Path, ordinal: int, slot: dict, row: dict, campaign: DiscoveryCampaign) -> dict:
    scope = output / f"slot-{ordinal:03d}"
    # One bounded shape correction in addition to environment action budget,
    # identically available to all arms. No transport retry.
    meter = campaign.meter(scope, row["remaining"] + 1)
    checkpoint = prepared / row["case"] / "checkpoint.sqlite3"
    db = scope / "episode.sqlite3"
    require(fork(checkpoint, db) == slot["checkpoint_digest"], "FORK_MISMATCH")
    build = builder(row["scenario"], row["original_arm"], slot["arm"])
    with episode(db, row["scenario"], resume=True) as send:
        result = run_episode(send, meter, campaign.request, max_actions=row["remaining"],
                             initial_history=row["history"], message_builder=build)
    stats = campaign.close(meter)
    reserves = [r for r in (strict_json(line) for line in meter.path.read_bytes().splitlines()) if r["type"] == "reserved"]
    require(reserves and reserves[0]["request_sha256"] == slot["initial_request_sha256"], "METERED_INITIAL_MISMATCH")
    verdict = verify(db)
    grade = score(db, checkpoint=checkpoint, reference_cost=len(row["witness_actions"]))
    require(snapshot_digest(checkpoint) == row["checkpoint_digest"], "CHECKPOINT_MUTATED")
    history = result["history"][len(row["history"]):]
    final = history[-1]["action"] if history else None
    record = {**slot, "ordinal": ordinal, "status": result["status"], "valid": verdict["valid"],
              "infra_invalid": infrastructure(result["status"], stats), "verification": verdict,
              "grade": grade, "actions": result["actions"], "correction_attempts": result["correction_attempts"],
              "public_continuation": history, "final_action": final, **stats}
    write(scope / "result.json", record)
    return record


def run_campaign(prepared: Path, output: Path, plan: dict, ids: set[str], request,
                 *, live: bool, marker: Path | None = None, fixture=None) -> dict:
    require(not output.exists() and not output.resolve().is_relative_to(prepared.resolve()), "OUTPUT_NOT_FRESH")
    require((live and marker is not None and not marker.exists() and fixture is None)
            or (not live and marker is None), "CAMPAIGN_ALREADY_STARTED_OR_INVALID_MODE")
    campaign = DiscoveryCampaign(CAP, request, plan["prior"], ids)
    require(CAP - campaign.carried >= RESERVATION, "CAMPAIGN_RESERVATION_LIMIT")
    setup = {"version": VERSION, "live": live, "plan_sha256": file_hash(prepared / "plan.json"),
             "plan": plan, "output": str(output.resolve()), "cap_usd": str(CAP)}
    if live:
        write(marker, setup)  # exclusive, durable; no resume
    output.mkdir(parents=True, exist_ok=False)
    write(output / "setup.json", setup)
    rows = {r["case"]: r for r in plan["cohort"]}
    results = []
    stop = None
    try:
        for ordinal, slot in enumerate(plan["slots"], 1):
            row = rows[slot["case"]]
            if fixture is not None:
                fixture.begin(slot, row)
            result = evaluate(prepared, output, ordinal, slot, row, campaign)
            results.append(result)
            if result["infra_invalid"]:
                require(result["status"] == "HTTP_502" and may_continue_502(output / f"slot-{ordinal:03d}"),
                        result["status"])
    except (ProviderError, OSError, ValueError, sqlite3.Error) as exc:
        stop = str(exc) if isinstance(exc, ProviderError) else "LOCAL_CAMPAIGN_FAILURE"
    totals = campaign.totals()
    accounted = False
    try:
        spent, pending, calls, new_ids = receipt_totals(output)
        accounted = (spent == Decimal(totals["estimated_usd"]) and pending == Decimal(totals["unresolved_reserved_usd"])
                     and calls == totals["calls_reserved"] and not ids.intersection(new_ids)
                     and len(new_ids) == calls-int(pending/RESERVATION))
    except (ProviderError, OSError, ValueError, KeyError, TypeError):
        pass
    if not accounted and stop is None:
        stop = "RECEIPTS_NOT_RECONCILED"
    seen = {r["ordinal"] for r in results}
    incomplete = [i for i in range(1, 55) if i not in seen and (output / f"slot-{i:03d}").exists()]
    missing = [i for i in range(1, 55) if i not in seen and i not in incomplete]
    exposure = campaign.carried + Decimal(totals["estimated_usd"]) + Decimal(totals["unresolved_reserved_usd"])
    summary = {**summarize(plan, results), **totals, "live": live, "version": VERSION,
               "plan_sha256": setup["plan_sha256"], "stop": stop, "accounting_reconciled": accounted,
               "schedule_exhausted": len(results) == 54, "complete": len(results) == 54 and
               not any(r["infra_invalid"] for r in results) and accounted and stop is None,
               "incomplete_ordinals": incomplete, "unattempted_ordinals": missing,
               "infra_invalid_ordinals": [r["ordinal"] for r in results if r["infra_invalid"]],
               "prior": plan["prior"], "cap_usd": str(CAP), "total_exposure_usd": str(exposure)}
    write(output / "summary.json", summary)
    return summary


class Fixture:
    """Trusted witness actions as fake model responses. Not evidence of ability."""
    def __init__(self):
        self.count = 0

    def begin(self, slot, row):
        self.slot, self.row = slot, row
        self.actions = list(row["witness_actions"])
        self.history = list(row["history"])
        self.index = 0
        self.correct = (slot["case"], slot["repetition"], slot["arm"]) == ("control-budget", 1, "reflection")
        self.correction_pending = self.correct
        if (slot["case"], slot["repetition"], slot["arm"]) == ("target-054", 1, "baseline"):
            self.actions = [row["original_final_action"]]
        if (slot["case"], slot["repetition"], slot["arm"]) == ("control-source", 1, "accounting"):
            self.actions = [{"name": "submit"}]

    def __call__(self, payload):
        self.count += 1
        public = strict_json(payload["messages"][1]["content"])
        history = public["history"]
        require(history[:len(self.history)] == self.history, "FIXTURE_PUBLIC_PREFIX")
        base = builder(self.row["scenario"], self.row["original_arm"], self.slot["arm"])(history, None)
        actual_instruction = public["instruction"]
        base_public = strict_json(base[1]["content"])
        if self.correct and self.index == 0 and not self.correction_pending:
            require("did not contain exactly one function call" in actual_instruction
                    and actual_instruction.endswith(base_public["instruction"].split("\n")[-1]),
                    "FIXTURE_CORRECTION_TREATMENT")
        else:
            require(payload["messages"] == base, "FIXTURE_MESSAGE_MISMATCH")
        if self.correction_pending:
            self.correction_pending = False
            r = response({"name": "get_objective"}, self.count)
            r["choices"][0]["finish_reason"] = "stop"
            r["choices"][0]["message"]["tool_calls"] = []
        else:
            require(self.index < len(self.actions), "FIXTURE_ACTION_OVERFLOW")
            r = response(self.actions[self.index], self.count)
            self.index += 1
        r["id"] = f"g49-fixture-{self.count}"
        return r


def qualify(candidate: Path, live: Path, historical: Path, output: Path) -> dict:
    plan, ids = prepare(candidate, live, historical, output)
    counts = Counter((s["case"], s["arm"]) for s in plan["slots"])
    checks = {"nine_exact_replayed_checkpoints": len(plan["cohort"]) == 9,
              "six_verified_recoveries_and_three_valid_controls": all(r["witness"]["valid"] for r in plan["cohort"])
              and sum(r["kind"] == "target" for r in plan["cohort"]) == 6,
              "balanced_54_slot_schedule": len(plan["slots"]) == 54 and len(counts) == 27 and set(counts.values()) == {2},
              "original_wire_request_hashes_match": True,  # prepare fails on mismatch
              "original_receipts_reconciled": len(ids) == 1332}
    # Compare only exact semantic content, not token equality.
    for row in plan["cohort"]:
        msgs = [builder(row["scenario"], row["original_arm"], arm)(row["history"], None) for arm in ARMS]
        publics = [strict_json(m[1]["content"]) for m in msgs]
        require(all(m[0] == msgs[0][0] for m in msgs)
                and all({k: v for k, v in p.items() if k != "instruction"} ==
                        {k: v for k, v in publics[0].items() if k != "instruction"} for p in publics),
                "TREATMENT_EVIDENCE_CHANGED")
    checks["identical_public_evidence_and_tool_configuration"] = True
    fixture = Fixture()
    with TemporaryDirectory() as tmp:
        fixture_root = Path(tmp) / "fixtures"
        summary = run_campaign(output, fixture_root, plan, ids, fixture, live=False, fixture=fixture)
        checks["all_fixture_slots_recorded"] = summary["recorded"] == 54 and summary["complete"]
        checks["two_injected_behavioral_failures_retained"] = summary["verified"] == 52 and summary["infrastructure_invalid"] == 0
        checks["fake_receipts_reconciled"] = summary["accounting_reconciled"] and summary["calls_reserved"] == fixture.count
        contrasts = {(r["case"], r["arm_minus_baseline"]): r for r in summary["contrasts"]}
        checks["rescue_and_control_harm_accounted"] = (contrasts.get(("target-054", "accounting"), {}).get("rescue") == 1
                and contrasts.get(("control-source", "accounting"), {}).get("harm") == 1)
        corrections = [load(p) for p in fixture_root.glob("slot-*/result.json") if load(p)["correction_attempts"]]
        checks["one_action_control_can_use_shape_correction"] = (len(corrections) == 1 and corrections[0]["valid"]
                and corrections[0]["case"] == "control-budget" and corrections[0]["calls_reserved"] == 2)
        checks["no_private_reasoning_persisted"] = all("PRIVATE_REASONING_NEVER_PERSIST" not in p.read_text(encoding="utf-8")
                                                       for p in fixture_root.rglob("*.json*"))
        # Retain fixture results, receipts and DBs rather than only totals.
        from shutil import copytree
        copytree(fixture_root, output / "fixture-campaign")
    checks["original_sources_and_archives_unchanged"] = len(admit(candidate, live, historical)[1]) == 1332
    report = {"version": VERSION, "valid": all(checks.values()), "checks": checks,
              "plan_sha256": file_hash(output / "plan.json"), "source_sha256": source_hashes(),
              "fixture_slots": summary["recorded"], "fixture_verified": summary["verified"],
              "fixture_calls": fixture.count, "live_model_calls": 0, "actual_spend_usd": "0"}
    write(output / "report.json", report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("qualify", "run"))
    for name in ("candidate", "live-campaign", "historical", "output"):
        parser.add_argument("--"+name, required=True, type=Path)
    parser.add_argument("--qualification", type=Path)
    parser.add_argument("--confirm-credit-only", action="store_true")
    parser.add_argument("--max-usd")
    args = parser.parse_args()
    try:
        if args.phase == "qualify":
            require(not args.qualification and not args.confirm_credit_only and not args.max_usd, "OFFLINE_ONLY")
            report = qualify(args.candidate, args.live_campaign, args.historical, args.output)
            print(canonical(report))
            return 0 if report["valid"] else 2
        require(args.qualification is not None and args.confirm_credit_only and args.max_usd == "3.00",
                "EXPLICIT_LIVE_AUTHORIZATION_REQUIRED")
        marker = args.live_campaign.parent / MARKER
        require(not marker.exists() and not args.output.exists(), "CAMPAIGN_ALREADY_STARTED_OR_OUTPUT_EXISTS")
        require(all(not args.output.resolve().is_relative_to(p.resolve()) for p in
                    (args.candidate, args.live_campaign, args.historical, args.qualification)), "OUTPUT_INSIDE_EVIDENCE")
        report = load(args.qualification / "report.json")
        require(report["valid"] and len(report["checks"]) == 13 and all(report["checks"].values())
                and report["version"] == VERSION and report["source_sha256"] == source_hashes()
                and report["live_model_calls"] == 0 and report["plan_sha256"] == file_hash(args.qualification / "plan.json"),
                "QUALIFICATION_INVALID")
        # Reconstruct checkpoint files and exact schedule from immutable originals.
        with TemporaryDirectory() as tmp:
            prepared = Path(tmp) / "prepared"
            plan, ids = prepare(args.candidate, args.live_campaign, args.historical, prepared)
            require(plan == load(args.qualification / "plan.json"), "QUALIFIED_PLAN_CHANGED")
            provider = SubQ(os.getenv("SUBQ_API_KEY", ""))
            require(provider.discover()["status"] == "available", "MODEL_NOT_LISTED")
            result = run_campaign(prepared, args.output, plan, ids, provider.complete, live=True, marker=marker)
        print(canonical(result))
        return 0 if result["complete"] else 2
    except (ProviderError, OSError, ValueError, KeyError, TypeError, sqlite3.Error) as exc:
        print(canonical({"status": "blocked", "error": str(exc) if isinstance(exc, ProviderError) else "LOCAL_QUALIFICATION_OR_CAMPAIGN_FAILURE"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
