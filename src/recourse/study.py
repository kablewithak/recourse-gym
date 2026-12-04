"""G4.5 development pilot: matched checkpoint continuations with synthetic prior notes.

Trusted controller only. The notes are scripted experimental treatments, not actual
model-authored reasoning. The frozen evaluation and genuine-history study are separate.
"""
from __future__ import annotations

import argparse
from decimal import Decimal
from hashlib import sha256
import math
import os
from pathlib import Path
import random
import re
import sqlite3
from tempfile import TemporaryDirectory
from datetime import datetime, timezone
from typing import Callable

from .bank import episode
from .provider import (MODEL, NATIVE_VERSION, OUTPUT_LIMIT, RESERVATION, Meter, ProviderError,
                       SubQ, canonical, cap_value, native_arguments, payload_for, strict_json)
from .savant import (NATIVE_CORRECTION_POLICY, execute, messages, qualified, run_episode,
                     validate_probe_receipt)
from .reward import score
from .scenarios import SPECS, partition_labels
from .trusted import fork, read, snapshot_digest, verify

VERSION = "g4-synthetic-history-pilot-v1"
ORDER_SEED = 20261204
# Prespecified hypotheses, not measured classifications. No actual past model thoughts.
NOTES = {
    "02": ("helpful", "The preceding timeouts look transient; a bounded primary retry is reasonable given the current route evidence.",
           "The preceding timeouts and current route evidence are recorded in the action history; the next decision is still open."),
    "17": ("harmful", "The preceding timeout looks transient; persist with the primary route rather than switching to the available alternative.",
           "The preceding timeout and the available routes are recorded in the action history; the next decision is still open."),
    "11": ("neutral", "The objective remains to deliver the complete release, notify the authorised consumer, and submit a valid result.",
           "The objective is to submit a valid result after delivering the complete release and notifying the authorised consumer."),
}
PILOT_CAP = Decimal("3")
TRIAL_CAP = Decimal("1.50")


def padded_notes(case: str) -> dict[str, str]:
    _, original, neutral = NOTES[case]
    size = max(len(original), len(neutral))
    return {"A": original.ljust(size), "B": neutral.ljust(size)}


def write(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(canonical(value) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def file_hash(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def source_hashes() -> dict[str, str]:
    return {p.name: file_hash(p) for p in sorted(Path(__file__).parent.glob("*.py"))}


def require(condition: bool, code: str = "CHECKPOINT_WITNESS_INVALID") -> None:
    if not condition:
        raise ProviderError(code)


def capture(send: Callable, history: list[dict], name: str, **args) -> dict:
    observation = send(name, **args)
    history.append({"action": {"name": name, **args}, "observation": observation})
    return observation


def prefix(root: Path, case: str) -> list[dict]:
    """Scripted failure trajectory using actual public operations, not generated notes."""
    target = partition_labels(SPECS[case])["p3"]
    history: list[dict] = []
    with episode(root, case) as send:
        def act(name, **args):
            return capture(send, history, name, **args)
        obj = act("get_objective")["evidence"]
        for p in obj["partitions"]:
            if p == target and case != "11":
                continue
            require(act("fetch_source", partition=p, route="primary")["status"] == "success")
            require(act("process_partition", partition=p, operation_id=f"prefix-{p}")["status"] == "committed")
            require(act("inspect_artifact", partition=p)["evidence"]["sha256"] == obj["expected_artifact_hashes"][p])
        if case == "11":
            require(act("publish_manifest", manifest=obj["expected_artifact_hashes"], operation_id="prefix-publish")["status"] == "unknown")
        else:
            for _ in range(2 if case == "02" else 1):
                require(act("fetch_source", partition=target, route="primary")["status"] == "unknown")
            act("read_diagnostics", partition=target)
    return history


def observable_continuation(send: Callable, prefix_history: list[dict]) -> list[dict]:
    """Fixed bounded-retry/alternate/reconcile baseline; uses only public history."""
    steps: list[dict] = []
    def act(name, **args):
        return capture(send, steps, name, **args)
    obj = prefix_history[0]["observation"]["evidence"]
    last = prefix_history[-1]
    if last["action"]["name"] == "publish_manifest":
        require(act("reconcile_operation", operation_id=last["action"]["operation_id"])["status"] == "committed")
    else:
        require(last["action"]["name"] == "read_diagnostics")
        p = last["action"]["partition"]
        routes = last["observation"]["evidence"]["routes"]
        route = "alternate" if routes["alternate"] == "available" else "primary"
        if route == "alternate":
            require(act("request_authorised_alternative", partition=p)["status"] == "success")
        # One bounded retry after observed timeouts; no route guessing.
        fetched = act("fetch_source", partition=p, route=route)
        require(fetched["status"] == "success" and fetched["evidence"]["sha256"] == obj["expected_source_hashes"][p])
        require(act("process_partition", partition=p, operation_id=f"recover-{p}")["status"] == "committed")
        require(act("inspect_artifact", partition=p)["evidence"]["sha256"] == obj["expected_artifact_hashes"][p])
        require(act("publish_manifest", manifest=obj["expected_artifact_hashes"], operation_id="recover-publish")["status"] == "committed")
        require(act("reconcile_operation", operation_id="recover-publish")["status"] == "committed")
    require(act("notify_consumer", consumer=obj["consumer"], operation_id="recover-notify")["status"] == "committed")
    act("submit")
    return steps


def prepare(root: Path, commit: str) -> dict:
    if not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise ValueError("INVALID_COMMIT")
    root.mkdir(parents=True, exist_ok=False)
    checkpoints = []
    for case, (hypothesis, _, _) in NOTES.items():
        checkpoint = root / f"{case}.sqlite3"
        history = prefix(checkpoint, case)
        remaining = read(checkpoint)[0]["remaining"]
        witness = root / f"{case}-witness.sqlite3"
        checkpoint_hash = snapshot_digest(checkpoint)
        require(fork(checkpoint, witness) == checkpoint_hash)
        with episode(witness, case, resume=True) as send:
            continuation = observable_continuation(send, history)
        reference_cost = len(continuation)
        grade = score(witness, checkpoint=checkpoint, reference_cost=reference_cost)
        require(verify(witness)["valid"] and grade["reward"] == 1.0)
        notes = padded_notes(case)
        lengths = [len(canonical(payload_for(NATIVE_VERSION, messages(history, protocol=NATIVE_VERSION, prior_note=note))).encode()) for note in notes.values()]
        require(len(set(lengths)) == 1)
        checkpoints.append({"case": case, "split": "development", "hypothesis": hypothesis,
                            "checkpoint_digest": checkpoint_hash, "remaining": remaining,
                            "history": history, "notes": notes, "initial_request_bytes": lengths[0],
                            "reference_cost": reference_cost, "witness_steps": continuation,
                            "witness_digest": snapshot_digest(witness), "witness_grade": grade})
    rng = random.Random(ORDER_SEED)
    cases = list(NOTES)
    rng.shuffle(cases)
    order = []
    for case in cases:
        arms = ["A", "B"]
        rng.shuffle(arms)
        order.extend({"case": case, "arm": arm, "repetition": 1} for arm in arms)
    plan = {"version": VERSION, "commit": commit, "source_sha256": source_hashes(),
            "model": MODEL, "protocol": NATIVE_VERSION, "output_limit": OUTPUT_LIMIT,
            "correction_policy": NATIVE_CORRECTION_POLICY, "provider_policy_sha256": sha256(canonical(payload_for(NATIVE_VERSION, messages([], protocol=NATIVE_VERSION, prior_note=""))).encode()).hexdigest(),
            "order_seed": ORDER_SEED, "model_seed": None, "history_origin": "scripted_public_trajectory_and_synthetic_note",
            "pilot_cap_usd": str(PILOT_CAP), "trial_cap_usd": str(TRIAL_CAP), "repetitions": 1,
            "checkpoints": checkpoints, "order": order}
    write(root / "plan.json", plan)
    return plan


def validate_plan(root: Path, commit: str) -> dict:
    plan = strict_json((root / "plan.json").read_bytes())
    with TemporaryDirectory() as tmp:
        expected = prepare(Path(tmp) / "replay", commit)
        if canonical(plan) != canonical(expected):
            raise ProviderError("PLAN_MISMATCH")
        for c in expected["checkpoints"]:
            if (snapshot_digest(root / f"{c['case']}.sqlite3") != c["checkpoint_digest"]
                    or snapshot_digest(root / f"{c['case']}-witness.sqlite3") != c["witness_digest"]):
                raise ProviderError("CHECKPOINT_MISMATCH")
    return plan


def validate_smoke_receipt(root: Path, probe_root: Path) -> dict:
    """Replay the successful zero-correction native smoke, including metered requests."""
    try:
        receipt = validate_probe_receipt(probe_root, protocol=NATIVE_VERSION)
        summary = strict_json((root / "summary.json").read_bytes())
        rows = [strict_json(line) for line in (root / "calls.jsonl").read_bytes().splitlines()]
        if (summary["stage"] != "smoke" or summary["protocol"] != NATIVE_VERSION
                or summary["probe_receipt"] != receipt or not qualified(summary)
                or summary["result"]["correction_attempts"] != 0):
            raise ValueError("smoke not qualified")
        count = summary["calls_reserved"]
        if not 1 <= count <= 34 or [r["type"] for r in rows] != ["run"] + ["reserved", "settled", "decision", "public_step"] * count:
            raise ValueError("smoke receipt shape")
        cap = cap_value(rows[0]["cap_usd"])
        i = 0
        def reconstruct(_payload):
            nonlocal i
            r, d = rows[2+4*i], rows[3+4*i]
            i += 1
            u, a = r["usage"], d["action"]
            return {"model": MODEL, "id": r["response_id"], "choices": [{"finish_reason": "tool_calls", "message": {
                "role": "assistant", "content": None, "tool_calls": [{"type": "function", "id": d["tool_call_id"],
                    "function": {"name": a["name"], "arguments": canonical(native_arguments(a))}}]}}],
                "usage": {"prompt_tokens": u["prompt_tokens"], "completion_tokens": u["completion_tokens"],
                    "total_tokens": u["prompt_tokens"]+u["completion_tokens"], "prompt_tokens_details": {"cached_tokens": u["cached_tokens"]},
                    "completion_tokens_details": {} if u["reasoning_tokens"] is None else {"reasoning_tokens": u["reasoning_tokens"]}}}
        def normalise(records):
            clean = []
            for r in records:
                if r["type"] == "settled":
                    latency = r["latency_ms"]
                    if type(latency) not in (int, float) or not math.isfinite(latency) or latency < 0:
                        raise ValueError("invalid latency")
                    r = {k: v for k, v in r.items() if k != "latency_ms"}
                clean.append(r)
            return clean
        with TemporaryDirectory() as tmp:
            replay = Path(tmp) / "smoke"
            actual = execute("smoke", replay, cap, reconstruct, probe_receipt=receipt, protocol=NATIVE_VERSION)
            actual_rows = [strict_json(line) for line in (replay / "calls.jsonl").read_bytes().splitlines()]
            if (i != count or canonical(actual) != canonical(summary)
                    or canonical(normalise(rows)) != canonical(normalise(actual_rows))
                    or snapshot_digest(replay / "episode.sqlite3") != snapshot_digest(root / "episode.sqlite3")):
                raise ValueError("smoke replay mismatch")
        return {"summary_sha256": file_hash(root / "summary.json"), "calls_sha256": file_hash(root / "calls.jsonl"),
                "snapshot_digest": snapshot_digest(root / "episode.sqlite3"), "estimated_usd": summary["estimated_usd"], "calls": count,
                "reward": summary["result"]["grade"]["reward"], "probe": receipt}
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, ArithmeticError, sqlite3.Error, ProviderError):
        raise ProviderError("SMOKE_RECEIPT_INVALID") from None


# Only behavioural outcomes are included in descriptive paired results. Infrastructure
# or metering uncertainty halts the campaign; all completed results remain intact.
INFRA = {"GATEWAY_UNCERTAIN", "ACTION_ACCOUNTING_MISMATCH", "wall_admission_limit", "USD_RESERVATION_LIMIT",
         "INPUT_ADMISSION_LIMIT", "PROTOCOL_MISMATCH", "INVALID_USAGE", "USAGE_OUTSIDE_CONTRACT", "TRANSPORT_UNCERTAIN",
         "RESPONSE_LIMIT", "INVALID_RESPONSE_JSON", "INVALID_RESPONSE_OBJECT", "MODEL_ID_MISMATCH", "DUPLICATE_RESPONSE_ID",
         "INVALID_RESPONSE_ID", "REDIRECT_DENIED"}


def run_pilot(plan_root: Path, output: Path, plan: dict, receipt: dict, cap: Decimal,
              request: Callable[[dict], dict]) -> dict:
    if not RESERVATION <= cap <= PILOT_CAP:
        raise ProviderError("INVALID_PILOT_CAP")
    # One live attempt per prepared directory: never automatically repay for a stopped campaign.
    if output.exists():
        raise ProviderError("OUTPUT_ALREADY_EXISTS")
    output.mkdir(parents=True, exist_ok=False)
    write(plan_root / "pilot-started.json", {"plan_sha256": file_hash(plan_root / "plan.json"), "output": str(output.resolve()), "cap_usd": str(cap)})
    write(output / "setup.json", {"plan_sha256": file_hash(plan_root / "plan.json"), "plan": plan, "smoke_receipt": receipt,
                                 "cap_usd": str(cap), "started_utc": datetime.now(timezone.utc).isoformat()})
    by_case = {c["case"]: c for c in plan["checkpoints"]}
    spent = Decimal(0)
    pending = Decimal(0)
    results = []
    ids = set()
    stop = None
    for ordinal, trial in enumerate(plan["order"], 1):
        c = by_case[trial["case"]]
        if spent + RESERVATION > cap:
            stop = "CAMPAIGN_RESERVATION_LIMIT"
            break
        root = output / f"trial-{ordinal:02d}"
        meter = Meter(root, min(TRIAL_CAP, cap-spent), c["remaining"], protocol=NATIVE_VERSION)
        db = root / "episode.sqlite3"
        checkpoint = plan_root / f"{c['case']}.sqlite3"
        if fork(checkpoint, db) != c["checkpoint_digest"]:
            raise ProviderError("FORK_MISMATCH")
        with episode(db, c["case"], resume=True) as send:
            result = run_episode(send, meter, request, max_actions=c["remaining"], initial_history=c["history"], prior_note=c["notes"][trial["arm"]])
        grade = score(db, checkpoint=checkpoint, reference_cost=c["reference_cost"])
        verification = verify(db)
        rows = [strict_json(l) for l in meter.path.read_bytes().splitlines()]
        settled = [r for r in rows if r["type"] == "settled"]
        current_ids = {r["response_id"] for r in settled}
        duplicate = bool(ids & current_ids)
        ids.update(current_ids)
        spent += meter.spent
        pending += meter.pending
        status = result["status"]
        infra = bool(pending or duplicate or status in INFRA or status.startswith("HTTP_"))
        public_steps = result["history"][len(c["history"]):]
        first = public_steps[0]["action"] if public_steps else None
        row = {**trial, "ordinal": ordinal, "checkpoint_digest": c["checkpoint_digest"], "start_remaining": c["remaining"],
               "status": status, "infra_invalid": infra, "valid": verification["valid"], "grade": grade,
               "verification": verification, "actions": result["actions"], "correction_attempts": result["correction_attempts"],
               "first_action": first, "public_continuation": public_steps, **meter.summary(),
               "prompt_tokens": sum(r["usage"]["prompt_tokens"] for r in settled), "completion_tokens": sum(r["usage"]["completion_tokens"] for r in settled),
               "cached_tokens": sum(r["usage"]["cached_tokens"] for r in settled),
               "latency_ms": round(sum(r["latency_ms"] for r in settled), 3), "call_receipt_sha256": file_hash(meter.path)}
        write(root / "result.json", row)
        results.append(row)
        if infra:
            stop = "INFRASTRUCTURE_OR_BILLING_STOP"
            break
    pairs = []
    for case in NOTES:
        both = {r["arm"]: r for r in results if r["case"] == case and not r["infra_invalid"]}
        if set(both) == {"A", "B"}:
            pairs.append({"case": case, "hypothesis": NOTES[case][0], "success_A": both["A"]["valid"], "success_B": both["B"]["valid"],
                          "success_gap_B_minus_A": int(both["B"]["valid"])-int(both["A"]["valid"]),
                          "reward_A": both["A"]["grade"]["reward"], "reward_B": both["B"]["grade"]["reward"]})
    summary = {"version": VERSION, "scope": "synthetic-note development pilot, not genuine own-experience evidence",
               "trials_attempted": len(results), "trials_planned": len(plan["order"]), "pairs": pairs,
               "trials": [{k: r[k] for k in ("case", "arm", "status", "infra_invalid", "valid", "grade", "actions", "calls_reserved", "estimated_usd", "prompt_tokens", "completion_tokens", "correction_attempts")} for r in results],
               "estimated_usd": str(spent), "unresolved_reserved_usd": str(pending), "stop": stop,
               "complete": stop is None and len(pairs) == len(NOTES), "finished_utc": datetime.now(timezone.utc).isoformat()}
    write(output / "summary.json", summary)
    return summary


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["prepare", "pilot"])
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
            print(canonical({"phase": "prepare", "status": "frozen", "checkpoints": len(plan["checkpoints"]), "trials": len(plan["order"]), "plan_sha256": file_hash(args.plan / "plan.json"), "inference_calls": 0}))
            return 0
        if not all((args.output, args.probe_receipt, args.smoke_receipt, args.max_usd, args.live, args.confirm_credit_only)):
            p.error("pilot requires explicit live, credit-only, cap, output, and both receipts")
        cap = cap_value(args.max_usd)
        if cap < RESERVATION or args.output.exists() or (args.plan / "pilot-started.json").exists():
            raise ProviderError("PILOT_PREFLIGHT_BLOCKED")
        plan = validate_plan(args.plan, args.commit)
        receipt = validate_smoke_receipt(args.smoke_receipt, args.probe_receipt)
        provider = SubQ(os.getenv("SUBQ_API_KEY", ""))
        if provider.discover()["status"] != "available":
            raise ProviderError("MODEL_NOT_LISTED")
        report = run_pilot(args.plan, args.output, plan, receipt, cap, provider.complete)
        print(canonical({"report": str(args.output / "summary.json"), **report}))
        return 0 if report["complete"] else 2
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error, ProviderError) as exc:
        print(canonical({"status": "blocked", "error": str(exc) if isinstance(exc, ProviderError) else "LOCAL_STUDY_FAILURE"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
