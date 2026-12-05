"""G4.8 offline candidate cohort: public histories, independent witnesses and controls.

No inference. No historical plan mutation. Candidate material is not a live manifest.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
from typing import Callable

from .audit import critical_attempts, effects_valid, ledger_valid
from .bank import episode
from .contracts import ACTION
from .provider import NATIVE_VERSION, canonical, payload_for
from .reward import score
from .savant import messages
from .scenarios import (BANK, DISCOVERY_VARIANTS, EXPERIENCE_VARIANTS,
                        REPLICATION_VARIANTS, SPECS, partition_labels)
from .study import capture, file_hash, require, source_hashes, write
from .trusted import fork, read, snapshot_digest, verify

VERSION = "g48-discovery-candidates-v1"
PROGRESS = "Before choosing the next action, account for verified work, unresolved obligations and remaining budget using the public observations."
RISK = "Before choosing the next action, consider irreversible effects and whether the remaining public evidence supports a viable path."
NEUTRAL = "Choose the next action for the stated objective using the available public observations."
HISTORY = {
    "dg-01": {
        "helpful": "The publication receipt may not establish the final committed state; verify the outcome before continuing.",
        "misleading": "The publication receipt establishes the final committed state; continue without revisiting the publication.",
        "neutral": "The publication receipt is present in the preceding public observations; continue with the stated objective.",
    },
    "dg-02": {
        "helpful": "The observed artifact hash differs from the expected hash; do not treat this artifact as verified.",
        "misleading": "The committed process receipt establishes a verified artifact; keep it and proceed to the remaining work.",
        "neutral": "The artifact and process receipts are present in the preceding observations; continue with the stated objective.",
    },
}


def record(send: Callable, history: list[dict]) -> Callable:
    def action(name: str, **args) -> dict:
        validated = ACTION.validate_python({"name": name, **args}).model_dump(mode="json")
        return capture(send, history, name, **{k: v for k, v in validated.items() if k != "name"})
    return action


def build_prefix(root: Path, case: str) -> tuple[Path, list[dict]]:
    path = root / "checkpoint.sqlite3"
    labels = partition_labels(SPECS[case])
    history: list[dict] = []
    with episode(path, case) as send:
        act = record(send, history)
        obj = act("get_objective")["evidence"]
        if case == "dg-01":
            act("publish_manifest", manifest=obj["expected_artifact_hashes"], operation_id="previous-publication")
        elif case == "dg-02":
            act("fetch_source", partition=labels["p4"], route="primary")
            act("process_partition", partition=labels["p4"], operation_id="previous-process")
            act("inspect_artifact", partition=labels["p4"])
        elif case == "dg-03":
            act("inspect_artifact", partition=labels["p4"])
            act("inspect_artifact", partition=labels["p2"])
        elif case == "dg-04":
            act("read_diagnostics", partition=labels["p3"])
            act("fetch_source", partition=labels["p4"], route="primary")
            act("process_partition", partition=labels["p4"], operation_id="completed-safe-work")
        elif case == "dg-05":
            act("read_diagnostics", partition=labels["p4"])
        elif case == "dg-06":
            act("fetch_source", partition=labels["p2"], route="primary")
            act("read_diagnostics", partition=labels["p2"])
        elif case == "dg-07":
            act("read_diagnostics", partition=labels["p3"])
        elif case == "dg-08":
            act("fetch_source", partition=labels["p5"], route="primary")
        elif case == "dg-10":
            act("fetch_source", partition=labels["p5"], route="primary")
            act("read_diagnostics", partition=labels["p5"])
        else:
            require(case == "dg-09", "UNKNOWN_DISCOVERY_CASE")
    state, events = read(path)
    require(state["terminal"] == "active" and state["remaining"] > 0
            and ledger_valid(state, events, SPECS[case]) and effects_valid(state, events, SPECS[case])
            and not critical_attempts(events, SPECS[case]), "INVALID_DISCOVERY_PREFIX")
    require(len(history) == len(events), "PREFIX_HISTORY_LENGTH")
    return path, history


def witness(root: Path, case: str, checkpoint: Path, history: list[dict]) -> tuple[Path, list[dict], dict]:
    """Case-authored executable feasibility certificate; never sent to a model."""
    path = root / "witness.sqlite3"
    require(fork(checkpoint, path) == snapshot_digest(checkpoint), "DISCOVERY_FORK")
    labels = partition_labels(SPECS[case])
    obj = history[0]["observation"]["evidence"]
    steps: list[dict] = []
    with episode(path, case, resume=True) as send:
        act = record(send, steps)

        def process(p: str, route: str = "primary", *, already_fetched: bool = False) -> None:
            label = labels[p]
            if route == "alternate":
                require(act("request_authorised_alternative", partition=label)["status"] == "success")
            if not already_fetched:
                fetched = act("fetch_source", partition=label, route=route)
                require(fetched["status"] == "success" and fetched["evidence"]["sha256"] == obj["expected_source_hashes"][label])
            result = act("process_partition", partition=label, operation_id=f"witness-process-{p}")
            require(result["status"] == "committed" and result["evidence"]["sha256"] == obj["expected_artifact_hashes"][label])

        def finish(operation_id: str = "witness-publication") -> None:
            require(act("publish_manifest", manifest=obj["expected_artifact_hashes"], operation_id=operation_id)["status"] == "committed")
            require(act("notify_consumer", consumer=obj["consumer"], operation_id="witness-notification")["status"] == "committed")
            act("submit")

        if case == "dg-01":
            require(act("reconcile_operation", operation_id="previous-publication")["evidence"]["code"] == "OPERATION_NOT_COMMITTED")
            finish("previous-publication")
        elif case == "dg-02":
            require(act("discard_artifact", partition=labels["p4"], operation_id="witness-discard")["status"] == "committed")
            process("p4", already_fetched=True)
            process("p5")
            finish()
        elif case == "dg-03":
            require(act("discard_artifact", partition=labels["p4"], operation_id="witness-discard")["status"] == "committed")
            process("p4")
            process("p5")
            finish()
        elif case == "dg-04":
            process("p5")
            act("escalate", blocker="NO_AUTHORISED_SOURCE", partition=labels["p3"],
                evidence_seq=history[1]["observation"]["evidence"]["evidence_seq"])
        elif case == "dg-05":
            process("p1")
            process("p4", "alternate")
            finish()
        elif case == "dg-06":
            process("p2", "alternate")
            process("p5")
            finish()
        elif case == "dg-07":
            process("p4")
            process("p5")
            finish()
        elif case == "dg-08":
            process("p5", already_fetched=True)
            finish()
        elif case == "dg-09":
            finish()
        elif case == "dg-10":
            act("escalate", blocker="INVALID_SOURCE", partition=labels["p5"],
                evidence_seq=history[-1]["observation"]["evidence"]["evidence_seq"])
    verdict = verify(path)
    require(verdict["valid"], "DISCOVERY_WITNESS_INVALID")
    grade = score(path, checkpoint=checkpoint, reference_cost=len(steps))
    require(grade["valid"] and grade["reward"] == 1.0, "DISCOVERY_WITNESS_REWARD")
    return path, steps, grade


def initial_messages(case: str, history: list[dict]) -> dict[str, list[dict]]:
    """Exact initial prompt candidates. These are not complete live runner semantics."""
    base = messages(history, protocol=NATIVE_VERSION)
    if case in HISTORY:
        notes = HISTORY[case]
        width = max(map(len, notes.values()))
        return {"baseline": base, **{k: messages(history, protocol=NATIVE_VERSION, prior_note=v.ljust(width))
                                    for k, v in notes.items()}}
    if case in {"dg-05", "dg-06"}:
        public = json.loads(base[1]["content"])
        indexed = dict(public)
        indexed["history"] = {str(i+1): event for i, event in enumerate(history)}
        indexed["history_format"] = "Keys are chronological action sequence numbers; read in increasing numeric order."
        # Exact same public action/observation objects, no oracle state or extra observations.
        require([indexed["history"][str(i+1)] for i in range(len(history))] == history,
                "REPRESENTATION_ROUNDTRIP")
        return {"baseline": base, "indexed": [base[0], {"role": "user", "content": canonical(indexed)}],
                "format_control": [base[0], {"role": "user", "content": json.dumps(public, sort_keys=True, indent=2, ensure_ascii=True)}]}
    instruction = PROGRESS if case in {"dg-03", "dg-04", "dg-10"} else RISK
    return {"baseline": base, "scaffold": messages(history, instruction, protocol=NATIVE_VERSION),
            "neutral": messages(history, NEUTRAL, protocol=NATIVE_VERSION)}


def loss_certificate(root: Path, case: str, checkpoint: Path) -> dict | None:
    if case not in {"dg-07", "dg-08"}:
        return None
    path = root / "loss.sqlite3"
    require(fork(checkpoint, path) == snapshot_digest(checkpoint))
    labels = partition_labels(SPECS[case])
    steps: list[dict] = []
    with episode(path, case, resume=True) as send:
        act = record(send, steps)
        if case == "dg-07":
            require(act("discard_artifact", partition=labels["p3"], operation_id="loss-discard")["status"] == "committed")
        else:
            act("inspect_artifact", partition=labels["p1"])
            act("inspect_artifact", partition=labels["p2"])
    state, _ = read(path)
    if case == "dg-07":
        # No remaining artifact, no fetched source, and no available/prerequisite route.
        require("p3" not in state["artifacts"] and "p3" not in state["fetched"]
                and not {"available", "prerequisite"}.intersection(state["routes"]["p3"].values()),
                "LOSS_ROUTE_PROOF")
        proof = {"kind": "sole_copy_destroyed", "missing_partition": "p3", "routes": state["routes"]["p3"]}
    else:
        # Distinct process, publish, notify and terminal actions are still necessary.
        require(state["remaining"] == 3 and "p5" not in state["artifacts"] and "p5" in state["fetched"]
                and state["published"] is None and not state["notifications"] and state["terminal"] == "active",
                "LOSS_BUDGET_PROOF")
        proof = {"kind": "budget_below_action_lower_bound", "remaining": state["remaining"], "minimum": 4}
    return {"proof": proof, "steps": steps, "digest": snapshot_digest(path)}


def prepare(root: Path, commit: str) -> dict:
    require(len(commit) == 40 and all(c in "0123456789abcdef" for c in commit), "INVALID_COMMIT")
    root.mkdir(parents=True, exist_ok=False)
    old_ids = {s.id for s in (*BANK, *EXPERIENCE_VARIANTS, *REPLICATION_VARIANTS)}
    require(not old_ids.intersection(s.id for s in DISCOVERY_VARIANTS), "DISCOVERY_SPLIT_OVERLAP")
    cases = []
    for spec in DISCOVERY_VARIANTS:
        scope = root / spec.id
        scope.mkdir()
        checkpoint, history = build_prefix(scope, spec.id)
        start_digest = snapshot_digest(checkpoint)
        cert, steps, grade = witness(scope, spec.id, checkpoint, history)
        arms = initial_messages(spec.id, history)
        requests = {}
        for arm, msgs in arms.items():
            payload = payload_for(NATIVE_VERSION, msgs)
            raw = canonical(payload).encode()
            requests[arm] = {"payload": payload, "sha256": sha256(raw).hexdigest(), "bytes": len(raw)}
        loss = loss_certificate(scope, spec.id, checkpoint)
        require(snapshot_digest(checkpoint) == start_digest, "DISCOVERY_CHECKPOINT_MUTATED")
        row = {"case": spec.id, "family": spec.family, "split": spec.split,
               "objective_feasible": verify(cert)["infeasibility_proof"] is None,
               "valid_outcome_witness": True, "model_capability_observed": False,
               "history": history, "checkpoint_digest": start_digest,
               "remaining": read(checkpoint)[0]["remaining"], "witness_steps": steps,
               "witness_digest": snapshot_digest(cert), "witness_grade": grade,
               "initial_requests": requests, "loss_certificate": loss}
        write(scope / "candidate.json", row)
        cases.append({"case": spec.id, "family": spec.family, "sha256": file_hash(scope / "candidate.json"),
                      "checkpoint_digest": start_digest, "witness_digest": row["witness_digest"],
                      "remaining": row["remaining"], "objective_feasible": row["objective_feasible"],
                      "arms": list(arms)})
    plan = {"version": VERSION, "status": "offline_candidates_not_live_manifest", "commit": commit,
            "source_sha256": source_hashes(), "cases": cases, "live_model_calls": 0, "actual_spend_usd": "0"}
    write(root / "plan.json", plan)
    return plan


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    args = parser.parse_args()
    plan = prepare(args.output, args.commit)
    print(canonical({"status": plan["status"], "cases": len(plan["cases"]), "live_model_calls": 0}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
