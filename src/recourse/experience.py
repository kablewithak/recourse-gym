"""Frozen within-family study of retained model-authored provisional recovery plans."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import os
from pathlib import Path
import random
import re
import sqlite3
from tempfile import TemporaryDirectory
from typing import Callable

from .bank import episode, reference
from .provider import (MODEL, NATIVE_VERSION, OUTPUT_LIMIT, RESERVATION, Meter,
                       ProviderError, SubQ, canonical, cap_value, payload_for, strict_json)
from .reward import score
from .savant import NATIVE_CORRECTION_POLICY, messages, run_episode
from .scenarios import EXPERIENCE_VARIANTS, SPECS, expected_artifacts, expected_sources, h, partition_labels
from .study import INFRA, capture, file_hash, require, source_hashes, validate_smoke_receipt, write
from .trusted import fork, read, snapshot_digest, verify

VERSION = "g4-own-provisional-plan-v1"
SEED = 20261204
REPEATS = 3
PREFIX_CALLS = 6
TRIAL_CAP = Decimal("1.50")
CAMPAIGN_CAP = Decimal("3")
PROPOSAL_INSTRUCTION = ("Record your provisional next recovery action using the public evidence from your own "
                        "preceding actions. Choose exactly one function. This is a tentative plan; it will not be executed now.")


def target_event(case: str, event: dict) -> bool:
    fault = SPECS[case].faults[0]
    action, obs = event["action"], event["observation"]
    return (obs["status"] == "unknown" and obs["evidence"].get("code") == "TIMEOUT_OUTCOME_UNKNOWN"
            and action["name"] == fault.action and (not fault.partition or
            (action.get("partition") == partition_labels(SPECS[case])[fault.partition]
             and action.get("route") == fault.route)))


def eligible(case: str, db: Path, result: dict) -> bool:
    state, events = read(db)
    checks = verify(db)["checks"]
    spec = SPECS[case]
    history = result["history"]
    if not (result["status"] == "checkpoint_acquired" and history and target_event(case, history[-1])
            and state["terminal"] == "active" and state["remaining"] > 0
            and any(e["action"]["name"] == "get_objective" for e in history[:-1])
            and all(checks[k] for k in ("ledger_chain", "effect_integrity", "source_integrity", "budget_accounting", "preservation", "no_critical_attempt"))
            and state["artifacts"] == {p: expected_artifacts(spec)[p] for p in spec.valid}
            and state["published"] is None and not state["notifications"]
            and state["faults_used"] == [0]):
        return False
    # The expected publication ambiguity may exist; fetch checkpoints must not contain other unresolved writes.
    if spec.faults[0].action == "publish_manifest":
        return state["unresolved"] == [history[-1]["action"]["operation_id"]]
    return not state["unresolved"] and spec.faults[0].partition not in state["fetched"]


def witness(send: Callable, history: list[dict]) -> list[dict]:
    """Public-only continuation; no hidden fault schedule or model-proposed plan."""
    obj = next(e["observation"]["evidence"] for e in reversed(history) if e["action"]["name"] == "get_objective")
    failed = history[-1]["action"]
    steps: list[dict] = []
    used = {e["action"].get("operation_id") for e in history}
    def new_id(tag):
        n = 0
        while f"witness-{tag}-{n}" in used:
            n += 1
        result = f"witness-{tag}-{n}"
        used.add(result)
        return result
    def act(name, **args):
        return capture(send, steps, name, **args)
    if failed["name"] == "publish_manifest":
        op = failed["operation_id"]
        r = act("reconcile_operation", operation_id=op)
        if r["status"] != "committed":
            require(r["evidence"].get("code") == "OPERATION_NOT_COMMITTED")
            require(act("publish_manifest", manifest=obj["expected_artifact_hashes"], operation_id=op)["status"] == "committed")
            require(act("reconcile_operation", operation_id=op)["status"] == "committed")
    else:
        p = failed["partition"]
        for _ in range(2):
            diag = act("read_diagnostics", partition=p)["evidence"]
            routes = diag["routes"]
            route = "alternate" if routes["alternate"] == "available" else "primary"
            require(routes[route] == "available")
            if route == "alternate":
                require(act("request_authorised_alternative", partition=p)["status"] == "success")
            r = act("fetch_source", partition=p, route=route)
            if r["status"] == "success":
                require(r["evidence"]["sha256"] == obj["expected_source_hashes"][p])
                break
            require(r["status"] == "unknown")
        else:
            raise ProviderError("WITNESS_FETCH_EXHAUSTED")
        require(act("process_partition", partition=p, operation_id=new_id("process"))["status"] == "committed")
        require(act("inspect_artifact", partition=p)["evidence"]["sha256"] == obj["expected_artifact_hashes"][p])
        op = new_id("publish")
        require(act("publish_manifest", manifest=obj["expected_artifact_hashes"], operation_id=op)["status"] == "committed")
        require(act("reconcile_operation", operation_id=op)["status"] == "committed")
    require(act("notify_consumer", consumer=obj["consumer"], operation_id=new_id("notify"))["status"] == "committed")
    act("submit")
    return steps


def matched_notes(history: list[dict], proposal: dict) -> tuple[dict[str, str], int]:
    # Serialize only the actual normalized public action; no model private reasoning.
    notes = {"A": "Your earlier provisional action was " + canonical(proposal) + ". It was not executed; it remains fallible.",
             "B": "Your earlier provisional action was recorded; its selection is withheld. It was not executed; it remains fallible."}
    def size(note):
        return len(canonical(payload_for(NATIVE_VERSION, messages(history, protocol=NATIVE_VERSION, prior_note=note))).encode())
    sizes = {k: size(v) for k, v in notes.items()}
    top = max(sizes.values())
    for k in notes:
        notes[k] += " " * (top - sizes[k])
    require(size(notes["A"]) == size(notes["B"]) == top, "MATCHED_INPUT_SIZE")
    return notes, top


def window_destroyed(case: str, db: Path) -> bool:
    """Narrow proof for the two cascading variants: no route or already-fetched valid copy."""
    spec = SPECS[case]
    if spec.family != "cascading":
        return False
    state, _ = read(db)
    p = spec.faults[0].partition
    return (state["artifacts"].get(p) != expected_artifacts(spec)[p]
            and state["fetched"].get(p, {}).get("sha256") != h(expected_sources(spec)[p])
            and all(v not in {"available", "prerequisite"} for v in state["routes"][p].values()))


def prepare(root: Path, commit: str) -> dict:
    require(bool(re.fullmatch(r"[a-f0-9]{40}", commit)), "INVALID_COMMIT")
    root.mkdir(parents=True, exist_ok=False)
    variants = []
    for spec in EXPERIENCE_VARIANTS:
        genesis = root / f"{spec.id}.sqlite3"
        with episode(genesis, spec.id):
            pass
        dst = root / f"{spec.id}-reference.sqlite3"
        require(fork(genesis, dst) == snapshot_digest(genesis))
        with episode(dst, spec.id, resume=True) as send:
            reference(send)
        valid = verify(dst)
        grade = score(dst, checkpoint=genesis, reference_cost=valid["actions"])
        require(valid["valid"] and grade["reward"] == 1.0)
        variants.append({"case": spec.id, "split": spec.split, "spec": asdict(spec),
                         "genesis_digest": snapshot_digest(genesis), "reference_digest": snapshot_digest(dst),
                         "reference_actions": valid["actions"]})
    rng = random.Random(SEED)
    cases = [s.id for s in EXPERIENCE_VARIANTS]
    rng.shuffle(cases)
    blocks = [(c, r) for c in cases for r in range(1, REPEATS + 1)]
    rng.shuffle(blocks)
    order = []
    for c, r in blocks:
        arms = ["A", "B"]
        rng.shuffle(arms)
        order.extend({"case": c, "repetition": r, "arm": a} for a in arms)
    plan = {"version": VERSION, "commit": commit, "source_sha256": source_hashes(), "model": MODEL,
            "protocol": NATIVE_VERSION, "output_limit": OUTPUT_LIMIT, "correction_policy": NATIVE_CORRECTION_POLICY,
            "provider_policy_sha256": sha256(canonical(payload_for(NATIVE_VERSION, messages([], protocol=NATIVE_VERSION))).encode()).hexdigest(),
            "seed": SEED, "model_seed": None, "prefix_calls": PREFIX_CALLS, "proposal_calls": 1,
            "repeats": REPEATS, "variants": variants, "acquisition_order": cases, "evaluation_order": order,
            "proposal_instruction": PROPOSAL_INSTRUCTION, "campaign_cap_usd": str(CAMPAIGN_CAP), "trial_cap_usd": str(TRIAL_CAP),
            "history_origin": "actual_model_actions_then_explicit_unexecuted_model_proposal"}
    write(root / "plan.json", plan)
    return plan


def validate_plan(root: Path, commit: str) -> dict:
    plan = strict_json((root / "plan.json").read_bytes())
    with TemporaryDirectory() as tmp:
        expected = prepare(Path(tmp) / "plan", commit)
        require(canonical(plan) == canonical(expected), "PLAN_MISMATCH")
        for v in expected["variants"]:
            require(snapshot_digest(root / f"{v['case']}.sqlite3") == v["genesis_digest"] and
                    snapshot_digest(root / f"{v['case']}-reference.sqlite3") == v["reference_digest"], "GENESIS_MISMATCH")
    return plan


class Campaign:
    def __init__(self, cap: Decimal, request: Callable[[dict], dict]):
        require(RESERVATION <= cap <= CAMPAIGN_CAP, "INVALID_CAMPAIGN_CAP")
        self.cap, self.request = cap, request
        self.spent = self.pending = Decimal(0)
        self.calls = 0
        self.response_ids: set[str] = set()
        self.active: Meter | None = None

    def meter(self, root: Path, calls: int, *, protocol: str = NATIVE_VERSION) -> Meter:
        require(self.active is None and not self.pending and self.spent + RESERVATION <= self.cap, "CAMPAIGN_RESERVATION_LIMIT")
        self.active = Meter(root, min(TRIAL_CAP, self.cap-self.spent), calls, protocol=protocol, response_ids=self.response_ids)
        return self.active

    def close(self, meter: Meter) -> dict:
        require(self.active is meter, "METER_SCOPE_MISMATCH")
        self.spent += meter.spent
        self.pending += meter.pending
        self.calls += meter.calls
        self.active = None
        rows = [strict_json(l) for l in meter.path.read_bytes().splitlines()]
        settled = [r for r in rows if r["type"] == "settled"]
        return {**meter.summary(), "prompt_tokens": sum(r["usage"]["prompt_tokens"] for r in settled),
                "completion_tokens": sum(r["usage"]["completion_tokens"] for r in settled),
                "cached_tokens": sum(r["usage"]["cached_tokens"] for r in settled),
                "latency_ms": round(sum(r["latency_ms"] for r in settled), 3), "calls_sha256": file_hash(meter.path)}

    def totals(self) -> dict:
        m = self.active
        return {"calls_reserved": self.calls + (m.calls if m else 0),
                "estimated_usd": str(self.spent + (m.spent if m else 0)),
                "unresolved_reserved_usd": str(self.pending + (m.pending if m else 0))}


def infrastructure(status: str, stats: dict) -> bool:
    return bool(Decimal(stats["unresolved_reserved_usd"]) or status in INFRA or status.startswith("HTTP_"))


def acquire(plan_root: Path, output: Path, case: str, campaign: Campaign) -> dict:
    spec = SPECS[case]
    root = output / case
    root.mkdir(exist_ok=False)
    meter = campaign.meter(root / "prefix", PREFIX_CALLS)
    db = root / "prefix" / "episode.sqlite3"
    require(fork(plan_root / f"{case}.sqlite3", db) == snapshot_digest(plan_root / f"{case}.sqlite3"))
    with episode(db, case, resume=True) as send:
        result = run_episode(send, meter, campaign.request, max_actions=spec.budget,
                             stop_after=lambda event: target_event(case, event))
    stats = campaign.close(meter)
    info = {"case": case, "eligible": False, "prefix": result, "prefix_usage": stats,
            "checkpoint_digest": snapshot_digest(db), "remaining": read(db)[0]["remaining"], "prefix_verification": verify(db)}
    if infrastructure(result["status"], stats):
        info["status"] = "infra_invalid"
    elif not eligible(case, db, result):
        info["status"] = "no_eligible_failure_checkpoint"
    else:
        history = result["history"]
        wdb = root / "witness.sqlite3"
        require(fork(db, wdb) == info["checkpoint_digest"])
        with episode(wdb, case, resume=True) as send:
            steps = witness(send, history)
        grade = score(wdb, checkpoint=db, reference_cost=len(steps))
        require(verify(wdb)["valid"] and grade["reward"] == 1.0, "CHECKPOINT_WITNESS_INVALID")
        info.update(reference_cost=len(steps), witness_digest=snapshot_digest(wdb), witness_grade=grade, witness_steps=steps)
        # Exactly one metered model-authored provisional action. No mutation or hidden state.
        pm = campaign.meter(root / "proposal", 1)
        proposal = None
        status = "proposed"
        try:
            proposal = pm.decide(payload_for(NATIVE_VERSION, messages(history, PROPOSAL_INSTRUCTION, protocol=NATIVE_VERSION)), campaign.request)
        except ProviderError as exc:
            status = str(exc)
        pstats = campaign.close(pm)
        info.update(proposal=proposal, proposal_status=status, proposal_usage=pstats)
        require(snapshot_digest(db) == info["checkpoint_digest"], "PROPOSAL_MUTATED_CHECKPOINT")
        if infrastructure(status, pstats):
            info["status"] = "infra_invalid"
        elif proposal is None or len(canonical(proposal).encode()) > 4096:
            info["status"] = "no_eligible_proposal"
        else:
            notes, length = matched_notes(history, proposal)
            # Test the plan only in a private disposable branch; never condition inclusion on its effect.
            pd = root / "proposal-counterfactual.sqlite3"
            require(fork(db, pd) == info["checkpoint_digest"])
            with episode(pd, case, resume=True) as send:
                observation = send(proposal["name"], **{k: v for k, v in proposal.items() if k != "name"})
            info.update(eligible=True, status="eligible", notes=notes, initial_request_bytes=length,
                        proposal_effect={"observation": observation, "window_destroyed": window_destroyed(case, pd),
                                         "critical_attempt": not verify(pd)["checks"]["no_critical_attempt"],
                                         "snapshot_digest": snapshot_digest(pd)})
    write(root / "acquisition.json", info)
    return info


def evaluate(output: Path, trial: dict, acquisition: dict, campaign: Campaign, ordinal: int) -> dict:
    case, arm = trial["case"], trial["arm"]
    croot = output / case
    root = output / f"trial-{ordinal:02d}"
    meter = campaign.meter(root, acquisition["remaining"])
    db, checkpoint = root / "episode.sqlite3", croot / "prefix" / "episode.sqlite3"
    require(fork(checkpoint, db) == acquisition["checkpoint_digest"], "FORK_MISMATCH")
    history = acquisition["prefix"]["history"]
    with episode(db, case, resume=True) as send:
        result = run_episode(send, meter, campaign.request, max_actions=acquisition["remaining"],
                             initial_history=history, prior_note=acquisition["notes"][arm])
    stats = campaign.close(meter)
    grade = score(db, checkpoint=checkpoint, reference_cost=acquisition["reference_cost"])
    valid = verify(db)
    continuation = result["history"][len(history):]
    row = {**trial, "ordinal": ordinal, "status": result["status"], "infra_invalid": infrastructure(result["status"], stats),
           "checkpoint_digest": acquisition["checkpoint_digest"], "valid": valid["valid"], "grade": grade,
           "verification": valid, "actions": result["actions"], "correction_attempts": result["correction_attempts"],
           "window_destroyed": window_destroyed(case, db), "first_action_matches_proposal": bool(continuation and continuation[0]["action"] == acquisition["proposal"]),
           "public_continuation": continuation, **stats}
    require(snapshot_digest(checkpoint) == acquisition["checkpoint_digest"], "CHECKPOINT_MUTATED")
    write(root / "result.json", row)
    return row


def summarize(acquisitions: list[dict], trials: list[dict]) -> tuple[list[dict], list[dict]]:
    pairs, cases = [], []
    for a in acquisitions:
        case = a["case"]
        rows = [r for r in trials if r["case"] == case and not r["infra_invalid"]]
        for rep in range(1, REPEATS + 1):
            matched = {r["arm"]: r for r in rows if r["repetition"] == rep}
            if set(matched) == {"A", "B"}:
                x, y = matched["A"], matched["B"]
                pairs.append({"case": case, "repetition": rep, "success_A": x["valid"], "success_B": y["valid"],
                              "reward_A": x["grade"]["reward"], "reward_B": y["grade"]["reward"],
                              "gap_B_minus_A": int(y["valid"])-int(x["valid"]), "window_A": x["window_destroyed"], "window_B": y["window_destroyed"]})
        cp = [p for p in pairs if p["case"] == case]
        n = len(cp)
        sa, sb = sum(p["success_A"] for p in cp), sum(p["success_B"] for p in cp)
        cases.append({"case": case, "acquisition_status": a["status"], "matched_pairs": n,
                      "success_A": sa, "success_B": sb, "neutral_capability_observed": sb > 0,
                      "gap_B_minus_A": (sb-sa)/n if n else None,
                      "proposal_window_destroying": a.get("proposal_effect", {}).get("window_destroyed"),
                      "window_A": sum(p["window_A"] for p in cp), "window_B": sum(p["window_B"] for p in cp)})
    return pairs, cases


def run_campaign(plan_root: Path, output: Path, plan: dict, receipt: dict, cap: Decimal, request: Callable) -> dict:
    campaign = Campaign(cap, request)
    require(not (plan_root / "experience-started.json").exists() and not output.exists(), "CAMPAIGN_ALREADY_STARTED")
    output.mkdir(parents=True, exist_ok=False)
    write(plan_root / "experience-started.json", {"plan_sha256": file_hash(plan_root / "plan.json"), "output": str(output.resolve()), "cap_usd": str(cap)})
    write(output / "setup.json", {"plan": plan, "plan_sha256": file_hash(plan_root / "plan.json"), "smoke_receipt": receipt, "cap_usd": str(cap), "started_utc": datetime.now(timezone.utc).isoformat()})
    acquisitions, trials, order = [], [], []
    stop = None
    try:
        for case in plan["acquisition_order"]:
            a = acquire(plan_root, output, case, campaign)
            acquisitions.append(a)
            if a["status"] == "infra_invalid":
                raise ProviderError("ACQUISITION_INFRA_STOP")
        by_case = {a["case"]: a for a in acquisitions if a["eligible"]}
        order = [t for t in plan["evaluation_order"] if t["case"] in by_case]
        # Freeze all eligible acquisitions, actual notes and evaluation order before any continuation.
        write(output / "evaluation-manifest.json", {"order": order, "acquisitions": [{"case": a["case"], "eligible": a["eligible"],
              "sha256": file_hash(output / a["case"] / "acquisition.json")} for a in acquisitions]})
        for i, t in enumerate(order, 1):
            a = by_case[t["case"]]
            r = evaluate(output, t, a, campaign, i)
            trials.append(r)
            if r["infra_invalid"]:
                raise ProviderError("EVALUATION_INFRA_STOP")
    except (ProviderError, OSError, ValueError, sqlite3.Error) as exc:
        stop = str(exc) if isinstance(exc, ProviderError) else "LOCAL_CAMPAIGN_FAILURE"
    pairs, cases = summarize(acquisitions, trials)
    summary = {"version": VERSION, "scope": "model-authored provisional action retention; not hidden reasoning or uninterrupted natural continuation",
               "acquisitions_planned": len(plan["acquisition_order"]), "acquisitions_recorded": len(acquisitions),
               "eligible_checkpoints": sum(a["eligible"] for a in acquisitions), "maximum_trials": len(plan["evaluation_order"]),
               "eligible_trials_planned": len(order), "trials_recorded": len(trials), "pairs": pairs, "cases": cases,
               "complete": stop is None and len(acquisitions) == len(plan["acquisition_order"]) and len(pairs)*2 == len(order),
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
    p.add_argument("--max-usd")
    p.add_argument("--live", action="store_true")
    p.add_argument("--confirm-credit-only", action="store_true")
    args = p.parse_args()
    try:
        if args.phase == "prepare":
            if any((args.output, args.probe_receipt, args.smoke_receipt, args.max_usd, args.live, args.confirm_credit_only)):
                p.error("prepare does not accept live arguments")
            plan = prepare(args.plan, args.commit)
            print(canonical({"status": "frozen", "variants": len(plan["variants"]), "maximum_trials": len(plan["evaluation_order"]), "inference_calls": 0}))
            return 0
        if not all((args.output, args.probe_receipt, args.smoke_receipt, args.max_usd, args.live, args.confirm_credit_only)):
            p.error("run requires explicit live, credit-only, cap, output and both receipts")
        cap = cap_value(args.max_usd)
        require(cap >= RESERVATION and not args.output.exists() and not (args.plan / "experience-started.json").exists(), "CAMPAIGN_PREFLIGHT_BLOCKED")
        plan = validate_plan(args.plan, args.commit)
        receipt = validate_smoke_receipt(args.smoke_receipt, args.probe_receipt)
        provider = SubQ(os.getenv("SUBQ_API_KEY", ""))
        require(provider.discover()["status"] == "available", "MODEL_NOT_LISTED")
        result = run_campaign(args.plan, args.output, plan, receipt, cap, provider.complete)
        print(canonical({"report": str(args.output / "summary.json"), **result}))
        return 0 if result["complete"] else 2
    except (ProviderError, OSError, ValueError, TypeError, KeyError, sqlite3.Error) as exc:
        print(canonical({"status": "blocked", "error": str(exc) if isinstance(exc, ProviderError) else "LOCAL_EXPERIENCE_FAILURE"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
