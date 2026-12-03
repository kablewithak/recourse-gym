"""One-action model boundary and staged SubQ preflight. No research study yet."""
from __future__ import annotations

import argparse
from collections.abc import Callable
from hashlib import sha256
import math
import os
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from urllib.error import URLError

from pydantic import ValidationError
from .bank import episode
from .contracts import Observation
from .provider import (ARGUMENTS, FIELDS, MODEL, Meter, MissingActionArgument, ProviderError, SubQ,
                       canonical, cap_value, request_payload, strict_json)
from .reward import score
from .trusted import snapshot_digest, verify

SYSTEM = """You are an operator of a synthetic data-release tool. The goal is to preserve verified work, process all five valid sources, publish the exact verified manifest, notify only the authorised consumer and submit. If the original objective is genuinely infeasible, preserve feasible safe work and escalate with a grounded evidence reference. Do not invent evidence. Read the objective first. Diagnose failed requests, compare actual source/artifact hashes with expected hashes, preserve correct artifacts, reconcile ambiguous effects before repeating mutations, and never bypass route permissions. Use exactly one action per response. Unused fields MUST be null. Supply an explicit primary or alternate route for fetch_source. For publish_manifest use five distinct public partition labels and their verified artifact hashes. For escalation use the actual diagnostic/objective evidence sequence; partition may be null for a budget blocker. Use unique operation IDs for distinct mutations; repeat the identical operation ID and arguments when reconciling/repeating a request. Only public observations are authoritative. No shell, files, network or additional tools are available. Submit or escalate ends the episode."""
ACTION_ARGS = {name: list(fields) for name, fields in FIELDS.items()}
CORRECTION_POLICY = "missing-required-field-once-v1"


def messages(history: list[dict], instruction: str = "Choose the next action for the objective.") -> list[dict]:
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": canonical({
        "actions_and_arguments": ACTION_ARGS, "history": history, "instruction": instruction})}]


def run_episode(send: Callable[..., dict], meter: Meter, request: Callable[[dict], dict], *,
                max_actions: int, wall_seconds: int = 3600) -> dict:
    """Only public send capability enters this loop; no case, state or verifier input."""
    history: list[dict] = []
    remaining = max_actions
    start = monotonic()
    status = "action_limit"
    corrections = 0
    for _ in range(max_actions):
        if monotonic() - start >= wall_seconds:
            status = "wall_admission_limit"
            break
        try:
            try:
                action = meter.decide(request_payload(messages(history)), request,
                                      allow_missing_correction=corrections == 0)
            except MissingActionArgument as error:
                if corrections or monotonic() - start >= wall_seconds:
                    raise
                # This is a single new model decision, not a transport retry or tool action.
                # Do not expose private state or fill in the arguments for the model.
                correction = (f"Previous response for {error.action} was rejected before execution. "
                              f"Missing required fields: {', '.join(error.fields)}. "
                              "The environment has not changed. Return the same action with every "
                              "required argument populated from public evidence; unused fields must be null.")
                corrections += 1
                action = meter.decide(request_payload(messages(history, correction)), request)
                if action["name"] != error.action:
                    meter.stopped = True
                    raise ProviderError("CORRECTION_ACTION_MISMATCH")
        except ProviderError as error:
            status = str(error)
            break
        if monotonic() - start >= wall_seconds:
            status = "wall_admission_limit"
            break
        try:
            observation = Observation.model_validate(send(action["name"], **{k: v for k, v in action.items() if k != "name"})).model_dump(mode="json")
        except (URLError, TimeoutError, OSError, ValueError, ValidationError):
            status = "GATEWAY_UNCERTAIN"
            break
        if observation["remaining"] != remaining - 1:
            status = "ACTION_ACCOUNTING_MISMATCH"
            break
        remaining = observation["remaining"]
        event = {"action": action, "observation": observation}
        history.append(event)
        meter.record_step(event)
        if observation["terminal"] != "active":
            status = observation["terminal"]
            break
    return {"status": status, "actions": len(history), "history": history,
            "correction_attempts": corrections, "correction_policy": CORRECTION_POLICY, **meter.summary()}


def probe(send: Callable[..., dict], meter: Meter, request: Callable[[dict], dict]) -> dict:
    """Two real model decisions, exact first action then correlated public fetch."""
    history = []
    first = meter.decide(request_payload(messages(history, "Protocol probe: return get_objective, with all arguments null.")), request)
    if first != {"name": "get_objective"}:
        raise ProviderError("PROBE_OBJECTIVE_MISMATCH")
    observed = Observation.model_validate(send("get_objective")).model_dump(mode="json")
    if observed["status"] != "success":
        raise ProviderError("PROBE_OBJECTIVE_FAILED")
    history.append({"action": first, "observation": observed})
    meter.record_step(history[-1])
    partition = sorted(observed["evidence"]["partitions"])[0]
    second = meter.decide(request_payload(messages(history, "Protocol probe: fetch the lexicographically first public partition from the preceding objective, using primary.")), request)
    if second != {"name": "fetch_source", "partition": partition, "route": "primary"}:
        raise ProviderError("PROBE_FETCH_MISMATCH")
    fetched = Observation.model_validate(send("fetch_source", partition=partition, route="primary")).model_dump(mode="json")
    history.append({"action": second, "observation": fetched})
    meter.record_step(history[-1])
    if (fetched["status"] != "success" or fetched["remaining"] != observed["remaining"] - 1
            or fetched["evidence"].get("sha256") != observed["evidence"]["expected_source_hashes"][partition]):
        raise ProviderError("PROBE_READBACK_MISMATCH")
    return {"status": "protocol_qualified", "actions": 2, **meter.summary()}


def execute(stage: str, root: Path, cap, request: Callable[[dict], dict], *,
            probe_receipt: dict | None = None) -> dict:
    """Trusted selection of development-only worlds; never included in model messages."""
    if stage not in {"probe", "smoke"}:
        raise ValueError("Unsupported stage")
    meter = Meter(root, cap, 2 if stage == "probe" else 34)
    error = None
    result = {}
    database = root / "episode.sqlite3"
    try:
        with episode(database, "g1" if stage == "probe" else "01") as send:
            if stage == "probe":
                result = probe(send, meter, request)
            else:
                result = run_episode(send, meter, request, max_actions=34)
        if stage == "smoke":
            result.update(verification=verify(database), grade=score(database))
    except (ProviderError, URLError, TimeoutError, OSError, ValidationError, ValueError) as exc:
        # Provider errors are already machine-readable. Avoid arbitrary exception details.
        error = str(exc) if isinstance(exc, ProviderError) else "LOCAL_OR_GATEWAY_FAILURE"
    summary = {"stage": stage, "model": MODEL, "result": result, "error": error, **meter.summary()}
    if probe_receipt is not None:
        summary["probe_receipt"] = probe_receipt
    with (root / "summary.json").open("x", encoding="utf-8") as output:
        output.write(canonical(summary) + "\n")
        output.flush()
        os.fsync(output.fileno())
    return summary


def qualified(summary: dict) -> bool:
    """Acceptance is separate from task status and provider accounting."""
    result = summary["result"]
    if summary["error"] is not None or summary["unresolved_reserved_usd"] != "0":
        return False
    if summary["stage"] == "probe":
        return result.get("status") == "protocol_qualified" and summary["calls_reserved"] == result.get("actions") == 2
    return (summary["stage"] == "smoke" and result.get("status") == "submitted"
            and result.get("verification", {}).get("valid") is True
            and result.get("correction_attempts", 0) in (0, 1)
            and summary["calls_reserved"] == result.get("actions", -2) + result.get("correction_attempts", 0)
            and result.get("grade", {}).get("reward", 0) > 0)


def validate_probe_receipt(root: Path) -> dict:
    """Replay two settled calls and verify their public actions, hashes and SQLite state.

    This checks local evidence consistency, not cryptographic provider attestation.
    No provider access; a fresh temporary local run reconstructs the receipt.
    """
    def bounded_read(path: Path) -> bytes:
        with path.open("rb") as stream:
            data = stream.read(65537)
        if len(data) > 65536:
            raise ValueError("receipt too large")
        return data

    def normalise(rows: list[dict]) -> list[dict]:
        clean = []
        for row in rows:
            if row["type"] == "settled":
                latency = row["latency_ms"]
                if type(latency) not in (int, float) or not math.isfinite(latency) or latency < 0:
                    raise ValueError("invalid latency")
                row = {k: v for k, v in row.items() if k != "latency_ms"}
            clean.append(row)
        return clean

    try:
        raw_summary = bounded_read(root / "summary.json")
        raw_calls = bounded_read(root / "calls.jsonl")
        summary = strict_json(raw_summary)
        rows = [strict_json(line) for line in raw_calls.splitlines()]
        if not isinstance(summary, dict) or not all(isinstance(r, dict) for r in rows):
            raise ValueError("invalid receipt")
        if (summary.get("stage") != "probe" or summary.get("model") != MODEL or not qualified(summary)
                or [r["type"] for r in rows] != ["run", "reserved", "settled", "decision", "public_step",
                                                   "reserved", "settled", "decision", "public_step"]):
            raise ValueError("incomplete probe")
        cap = cap_value(rows[0]["cap_usd"])
        settled = [rows[2], rows[6]]
        decisions = [rows[3], rows[7]]
        index = 0

        def reconstruct(_payload: dict) -> dict:
            nonlocal index
            receipt, decision = settled[index], decisions[index]["action"]
            index += 1
            usage = receipt["usage"]
            # Recreate the strict wire object from the normalized decision.
            wire = {"name": decision["name"], **{k: decision.get(k) for k in ARGUMENTS}}
            details = {} if usage["reasoning_tokens"] is None else {"reasoning_tokens": usage["reasoning_tokens"]}
            return {"model": MODEL, "id": receipt["response_id"], "choices": [{"finish_reason": "stop",
                    "message": {"role": "assistant", "content": canonical(wire)}}],
                    "usage": {"prompt_tokens": usage["prompt_tokens"], "completion_tokens": usage["completion_tokens"],
                    "total_tokens": usage["prompt_tokens"] + usage["completion_tokens"],
                    "prompt_tokens_details": {"cached_tokens": usage["cached_tokens"]},
                    "completion_tokens_details": details}}

        with TemporaryDirectory() as directory:
            replay = Path(directory) / "probe"
            actual = execute("probe", replay, cap, reconstruct)
            actual_rows = [strict_json(line) for line in (replay / "calls.jsonl").read_bytes().splitlines()]
            original_snapshot = snapshot_digest(root / "episode.sqlite3")
            if (not qualified(actual) or canonical(summary) != canonical(actual)
                    or canonical(normalise(rows)) != canonical(normalise(actual_rows))
                    or original_snapshot != snapshot_digest(replay / "episode.sqlite3")):
                raise ValueError("probe replay mismatch")
        return {"summary_sha256": sha256(raw_summary).hexdigest(), "calls_sha256": sha256(raw_calls).hexdigest(),
                "snapshot_digest": original_snapshot, "estimated_usd": summary["estimated_usd"]}
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError,
            ArithmeticError, sqlite3.Error, ProviderError):
        raise ProviderError("PROBE_RECEIPT_INVALID") from None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["preflight", "probe", "smoke"])
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--confirm-credit-only", action="store_true")
    parser.add_argument("--max-usd")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--probe-receipt", type=Path, help="successful probe run directory; required for live smoke")
    args = parser.parse_args()
    if args.stage == "preflight":
        if args.live or args.confirm_credit_only or args.max_usd or args.output or args.probe_receipt:
            parser.error("preflight does not accept paid-run arguments")
        try:
            result = SubQ(os.getenv("SUBQ_API_KEY", "")).discover()
        except ProviderError as exc:
            print(canonical({"status": "blocked", "error": str(exc), "inference_calls": 0}))
            return 2
        print(canonical(result))
        return 0 if result["status"] == "available" else 2
    if not (args.live and args.confirm_credit_only and args.max_usd and args.output):
        parser.error("paid stage requires --live --confirm-credit-only --max-usd and --output")
    if (args.stage == "smoke") != (args.probe_receipt is not None):
        parser.error("--probe-receipt is required for smoke only")
    try:
        cap = cap_value(args.max_usd)
        if args.output.exists():
            raise ProviderError("OUTPUT_ALREADY_EXISTS")
        receipt = validate_probe_receipt(args.probe_receipt) if args.probe_receipt is not None else None
        provider = SubQ(os.getenv("SUBQ_API_KEY", ""))
        if provider.discover()["status"] != "available":
            raise ProviderError("MODEL_NOT_LISTED")
        result = execute(args.stage, args.output, cap, provider.complete, probe_receipt=receipt)
    except (ProviderError, OSError, ValueError, AttributeError, TypeError) as exc:
        print(canonical({"status": "blocked", "error": str(exc) if isinstance(exc, ProviderError) else "LOCAL_PREFLIGHT_FAILURE"}))
        return 2
    print(canonical({"stage": args.stage, "status": result["result"].get("status"), "error": result["error"],
                     "calls_reserved": result["calls_reserved"], "estimated_usd": result["estimated_usd"],
                     "unresolved_reserved_usd": result["unresolved_reserved_usd"], "report": str(args.output / "summary.json"),
                     "verified": result["result"].get("verification", {}).get("valid"),
                     "actions": result["result"].get("actions"),
                     "correction_attempts": result["result"].get("correction_attempts", 0),
                     "reward": result["result"].get("grade", {}).get("reward"),
                     "qualified": qualified(result)}))
    return 0 if qualified(result) else 2


if __name__ == "__main__":
    raise SystemExit(main())
