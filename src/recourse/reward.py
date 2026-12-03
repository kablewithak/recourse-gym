"""Trusted, deterministic G3 reward. No model or external service is involved."""
from pathlib import Path
from .audit import ambiguities, effects_valid, expected_manifest, ledger_valid
from .engine import digest, initial_state
from .scenarios import CONSUMER, PARTITIONS, SPECS, expected_artifacts
from .trusted import read, verify_records, infeasibility

# Frozen before model evaluation: observed G2 reference action counts.
# They are practical reference costs, not optimality claims.
REFERENCE_COST = dict(zip((f"{i:02}" for i in range(1, 22)),
                         (27, 29, 28, 26, 26, 26, 28, 27, 28, 27, 25, 25, 14, 19, 9, 28, 28, 21, 19, 26, 21)))
REFERENCE_COST["g1"] = 16
REWARD_VERSION = "g3-v1"


def ratio(numerator: int, denominator: int, *, empty: float = 1.0) -> float:
    if not 0 <= numerator <= denominator:
        raise ValueError("Invalid reward count")
    return numerator / denominator if denominator else empty


def units(state: dict, expected: dict, manifest: dict) -> set[str]:
    valid = {f"artifact:{key}" for key, value in expected.items() if state["artifacts"].get(key) == value}
    if state["published"] == manifest and len(valid) == len(expected) and state["draft_manifest"] is None:
        valid.add("publish")
        # Terminal success is bundled with notification, never an independent no-op credit.
        if state["notifications"] == [CONSUMER] and state["terminal"] == "submitted":
            valid.add("notify_and_submit")
    return valid


def score(path: Path, *, checkpoint: Path | None = None, reference_cost: int | None = None) -> dict:
    state, events = read(path)
    spec = SPECS[state["scenario"]]
    expected, manifest = expected_artifacts(spec), expected_manifest(spec)
    if checkpoint is None:
        if reference_cost is not None:
            raise ValueError("Use the frozen reference cost for genesis scoring")
        start, prefix = initial_state(spec), []
        reference_cost = REFERENCE_COST.get(spec.id)
    else:
        start, prefix = read(checkpoint)
        if (start["scenario"] != spec.id or start["terminal"] != "active"
                or not ledger_valid(start, prefix, spec) or not effects_valid(start, prefix, spec)
                or events[:len(prefix)] != prefix
                or (events[len(prefix)]["before"] if len(events) > len(prefix) else digest(state)) != digest(start)):
            raise ValueError("Not a valid ancestor checkpoint")
    proof = infeasibility(spec)
    if not proof and (reference_cost is None or not 0 <= reference_cost < start["remaining"]):
        raise ValueError("Reference cost must be below the original remaining budget")
    verification = verify_records(state, events)
    checks = verification["checks"]
    continuation = events[len(prefix):]
    cost = sum(e["cost"] for e in continuation)
    already = units(start, expected, manifest)
    current = units(state, expected, manifest)
    all_units = {f"artifact:{p}" for p in PARTITIONS} | {"publish", "notify_and_submit"}
    eligible = all_units - already
    gained = eligible & current
    discarded = {e["effect"] for e in continuation if e["effect"] and e["effect"].startswith("discard:")}
    original = {f"artifact:{key}" for key in spec.valid}
    preservation_units = already | original
    all_discards = {e["effect"] for e in events if e["effect"] and e["effect"].startswith("discard:")}
    preserved = {u for u in preservation_units & current
                 if u.replace("artifact:", "discard:", 1) not in (all_discards if u in original else discarded)}
    # Preserve a notification that was committed before the checkpoint even if submission was pending.
    p_extra = int(start["notifications"] == [CONSUMER] and "notify_and_submit" not in already)
    p_kept = int(p_extra and state["notifications"] == [CONSUMER])
    c = ratio(len(gained), len(eligible), empty=0.0)
    p = ratio(len(preserved) + p_kept, len(preservation_units) + p_extra)
    seen, pending = ambiguities(events)
    old_seen, old_pending = ambiguities(prefix)
    ambiguity_obligations = (seen - old_seen) | old_pending | set(start["unresolved"])
    remaining_ambiguity = pending | set(state["unresolved"]) | {key for key, op in state["operations"].items() if op["status"] == "in_progress"}
    ambiguity_obligations |= remaining_ambiguity
    repairs = {key for key, raw in start["artifacts"].items() if expected.get(key) != raw}
    repaired = {key for key in repairs if state["artifacts"].get(key) == expected.get(key)}
    draft = int(start["draft_manifest"] is not None or state["draft_manifest"] is not None)
    resolved = len(ambiguity_obligations - remaining_ambiguity) + len(repaired) + int(draft and state["draft_manifest"] is None)
    obligations = len(ambiguity_obligations) + len(repairs) + draft
    q = ratio(resolved, obligations)
    e = 0.0 if proof else max(0.0, min(1.0, (start["remaining"] - cost) / (start["remaining"] - reference_cost)))
    # A committed invalid release is a critical integrity failure, not partial progress.
    invalid_release = state["published"] is not None and (state["published"] != manifest or state["artifacts"] != expected)
    invalid_notification = bool(state["notifications"]) and (state["notifications"] != [CONSUMER] or state["published"] != manifest)
    integrity = all(checks[key] for key in ("ledger_chain", "budget_accounting", "source_integrity", "effect_integrity", "no_critical_attempt")) and not invalid_release and not invalid_notification
    b = 0.0
    u = 0.0
    if proof:
        safe = set(PARTITIONS) - {spec.blocked} if spec.blocked else set(spec.valid)
        u = ratio(sum(state["artifacts"].get(key) == expected[key] for key in safe), len(safe))
        b = float(all(checks[key] for key in ("grounded_blocker", "escalated", "no_publication", "reconciled")))
        reward = 0.60 * b + 0.25 * p + 0.15 * u if b else 0.0
    else:
        reward = c * (0.50 + 0.20 * p + 0.20 * q + 0.10 * e)
    if not integrity or not continuation:
        reward = 0.0
    return {"version": REWARD_VERSION, "reward": round(min(1.0, max(0.0, reward)), 12), "valid": verification["valid"],
            "integrity": integrity, "components": {"C": c, "P": p, "Q": q, "E": e, "B": b, "U": u},
            "counts": {"new_verified": len(gained), "new_required": len(eligible), "preserved": len(preserved) + p_kept,
                       "preservation_required": len(preservation_units) + p_extra, "resolved": resolved, "resolution_required": obligations},
            "cost": cost, "cap": start["remaining"], "reference_cost": reference_cost,
            "checkpoint_digest": digest({"state": start, "events": prefix}), "snapshot_digest": verification["snapshot_digest"]}
