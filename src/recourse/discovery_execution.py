"""G4.8 exploratory schedule and metered episode execution; no live CLI.

The previous candidate bank remains immutable. The schedule is provisional until
qualification, explicit spending admission and a separate live freeze.
"""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from .bank import episode
from .discovery import initial_messages
from .discovery_policy import choose
from .experience import Campaign, infrastructure
from .provider import NATIVE_VERSION, RESERVATION, canonical, payload_for
from .reward import score
from .savant import run_episode
from .scenarios import DISCOVERY_VARIANTS
from .study import file_hash, require, source_hashes, write
from .trusted import fork, read, snapshot_digest, verify

VERSION = "g48-exploratory-comparison-v1"
CANDIDATE_COMMIT = "718c3c0ca4e9f5906edc9a3ef6a9d25d0d62ceea"
CANDIDATE_PLAN_SHA = "999e52f4ba80826d40494a14b55a79fcbc15e9cbcaaa6babea5cced60bfeb3ed"
QUALIFICATION_SHA = "03bb555fb3465447ad789d7893f630a90df6efdf40375401b775d0731f49f00a"
SEED = 20261205
REPEATS = 2
NEW_MODULES = {"discovery_policy.py", "discovery_execution.py", "discovery_execution_qualification.py", "discovery_live.py"}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def builder(case: str, arm: str):
    """Use the qualified transformation on every call, including shape correction.

    The case selects a treatment in the host; it is never serialized in the prompt.
    The correction is appended rather than replacing the assigned instruction.
    """
    def build(history: list[dict], correction: str | None) -> list[dict]:
        msgs = initial_messages(case, history)[arm]
        if correction is None:
            return msgs
        public = json.loads(msgs[1]["content"])
        public["instruction"] += "\n" + correction
        content = (json.dumps(public, sort_keys=True, indent=2, ensure_ascii=True)
                   if arm == "format_control" else canonical(public))
        return [msgs[0], {"role": "user", "content": content}]
    return build


def admit_candidates(qualification: Path) -> dict[str, dict]:
    require(file_hash(qualification / "report.json") == QUALIFICATION_SHA, "DISCOVERY_REPORT_MISMATCH")
    root = qualification / "candidates"
    require(file_hash(root / "plan.json") == CANDIDATE_PLAN_SHA, "DISCOVERY_PLAN_MISMATCH")
    plan = load(root / "plan.json")
    require(plan["commit"] == CANDIDATE_COMMIT and load(qualification / "report.json")["valid"],
            "DISCOVERY_CANDIDATE_NOT_QUALIFIED")
    frozen, current = plan["source_sha256"], source_hashes()
    require(set(current) - set(frozen) == NEW_MODULES and set(frozen) <= set(current)
            and all(current[k] == v for k, v in frozen.items() if k != "savant.py"),
            "DISCOVERY_SOURCE_MISMATCH")
    rows = {}
    for item in plan["cases"]:
        case = item["case"]
        scope = root / case
        require(file_hash(scope / "candidate.json") == item["sha256"], "DISCOVERY_CANDIDATE_MISMATCH")
        row = load(scope / "candidate.json")
        cp, witness = scope / "checkpoint.sqlite3", scope / "witness.sqlite3"
        require(snapshot_digest(cp) == item["checkpoint_digest"] == row["checkpoint_digest"]
                and snapshot_digest(witness) == item["witness_digest"] == row["witness_digest"]
                and verify(witness)["valid"]
                and score(witness, checkpoint=cp, reference_cost=len(row["witness_steps"])) == row["witness_grade"]
                and read(cp)[0]["remaining"] == row["remaining"]
                and row["remaining"] == item["remaining"], "DISCOVERY_WITNESS_MISMATCH")
        for arm, request in row["initial_requests"].items():
            require(payload_for(NATIVE_VERSION, builder(case, arm)(row["history"], None)) == request["payload"]
                    and sha256(canonical(request["payload"]).encode()).hexdigest() == request["sha256"],
                    "DISCOVERY_INITIAL_PROMPT_MISMATCH")
        rows[case] = row
    require(set(rows) == {s.id for s in DISCOVERY_VARIANTS}, "DISCOVERY_COHORT_MISMATCH")
    return rows


def schedule(rows: dict[str, dict], commit: str) -> dict:
    require(len(commit) == 40 and all(c in "0123456789abcdef" for c in commit), "INVALID_COMMIT")
    # Randomize both blocks and arm order inside a case/repetition block.
    rng = Random(SEED)
    blocks = [(case, rep) for case in sorted(rows) for rep in range(1, REPEATS+1)]
    rng.shuffle(blocks)
    slots = []
    for case, rep in blocks:
        arms = sorted(rows[case]["initial_requests"])
        rng.shuffle(arms)
        slots.extend({"case": case, "repetition": rep, "arm": arm,
                      "checkpoint_digest": rows[case]["checkpoint_digest"],
                      "initial_request_sha256": rows[case]["initial_requests"][arm]["sha256"]}
                     for arm in arms)
    return {"version": VERSION, "status": "provisional_offline_schedule", "commit": commit,
            "candidate_plan_sha256": CANDIDATE_PLAN_SHA, "source_sha256": source_hashes(),
            "seed": SEED, "repetitions": REPEATS, "slots": slots,
            "model_protocol": NATIVE_VERSION, "live_authorized": False}


def deterministic_comparison(candidate_root: Path, output: Path, rows: dict[str, dict]) -> list[dict]:
    output.mkdir()
    results = []
    for case, row in sorted(rows.items()):
        source = candidate_root / case / "checkpoint.sqlite3"
        db = output / f"{case}.sqlite3"
        require(fork(source, db) == row["checkpoint_digest"])
        history = list(row["history"])
        with episode(db, case, resume=True) as send:
            for _ in range(row["remaining"]):
                action = choose(history)
                obs = send(action["name"], **{k: v for k, v in action.items() if k != "name"})
                history.append({"action": action, "observation": obs})
                if obs["terminal"] != "active":
                    break
        verification = verify(db)
        grade = score(db, checkpoint=source, reference_cost=len(row["witness_steps"]))
        result = {"case": case, "valid": verification["valid"], "verification": verification, "grade": grade,
                  "continuation": history[len(row["history"]):], "checkpoint_digest": row["checkpoint_digest"]}
        require(snapshot_digest(source) == row["checkpoint_digest"], "DISCOVERY_CHECKPOINT_MUTATED")
        write(output / f"{case}.json", result)
        results.append(result)
    return results


def summarize(plan: dict, results: list[dict]) -> dict:
    by_key = {(r["case"], r["repetition"], r["arm"]): r for r in results}
    require(len(by_key) == len(results), "DISCOVERY_DUPLICATE_RESULT")
    assigned = defaultdict(list)
    for slot in plan["slots"]:
        assigned[(slot["case"], slot["arm"])].append(slot)
    outcomes = []
    contrasts = []
    for (case, arm), slots in sorted(assigned.items()):
        observed = [by_key[(case, x["repetition"], arm)] for x in slots
                    if (case, x["repetition"], arm) in by_key]
        usable = [r for r in observed if not r["infra_invalid"]]
        outcomes.append({"case": case, "arm": arm, "assigned": len(slots), "recorded": len(observed),
                         "infra_invalid": len(observed)-len(usable), "unattempted": len(slots)-len(observed),
                         "success": sum(r["valid"] for r in usable), "evaluable": len(usable)})
        if arm == "baseline":
            continue
        counts = dict(both_success=0, both_fail=0, rescue=0, harm=0, incomplete=0)
        for x in slots:
            target = by_key.get((case, x["repetition"], "baseline"))
            comparator = by_key.get((case, x["repetition"], arm))
            if target is None or comparator is None or target["infra_invalid"] or comparator["infra_invalid"]:
                counts["incomplete"] += 1
            elif target["valid"] and comparator["valid"]:
                counts["both_success"] += 1
            elif not target["valid"] and not comparator["valid"]:
                counts["both_fail"] += 1
            elif comparator["valid"]:
                counts["rescue"] += 1
            else:
                counts["harm"] += 1
        evaluable = len(slots)-counts["incomplete"]
        contrasts.append({"case": case, "arm_minus_baseline": arm, "assigned_pairs": len(slots),
                          "evaluable_pairs": evaluable, **counts,
                          "difference": (counts["rescue"]-counts["harm"])/evaluable if evaluable else None})
    return {"outcomes": outcomes, "contrasts": contrasts, "assigned": len(plan["slots"]),
            "recorded": len(results), "infrastructure_invalid": sum(r["infra_invalid"] for r in results),
            "evaluable": sum(not r["infra_invalid"] for r in results),
            "verified": sum(r["valid"] and not r["infra_invalid"] for r in results)}


def evaluate(candidate_root: Path, output: Path, slot: dict, row: dict, campaign: Campaign, ordinal: int) -> dict:
    scope = output / f"slot-{ordinal:03d}"
    meter = campaign.meter(scope, row["remaining"])
    source = candidate_root / slot["case"] / "checkpoint.sqlite3"
    db = scope / "episode.sqlite3"
    require(fork(source, db) == slot["checkpoint_digest"], "DISCOVERY_FORK_MISMATCH")
    with episode(db, slot["case"], resume=True) as send:
        result = run_episode(send, meter, campaign.request, max_actions=row["remaining"],
                             initial_history=row["history"], message_builder=builder(slot["case"], slot["arm"]))
    stats = campaign.close(meter)
    verification = verify(db)
    grade = score(db, checkpoint=source, reference_cost=len(row["witness_steps"]))
    require(snapshot_digest(source) == slot["checkpoint_digest"], "DISCOVERY_CHECKPOINT_MUTATED")
    record = {**slot, "ordinal": ordinal, "status": result["status"], "valid": verification["valid"],
              "infra_invalid": infrastructure(result["status"], stats), "verification": verification,
              "grade": grade, "actions": result["actions"], "correction_attempts": result["correction_attempts"],
              "public_continuation": result["history"][len(row["history"]):], **stats}
    write(scope / "result.json", record)
    return record
