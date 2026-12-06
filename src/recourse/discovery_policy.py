"""Deterministic checkpoint comparator using only the public action/observation history.

Domain-specific policy for discovery, not an oracle, universal planner or model.
Never receives a scenario, witness, verifier or database.
"""
from __future__ import annotations

from .contracts import ACTION
from .provider import ProviderError


def choose(history: list[dict]) -> dict:
    if not history:
        return {"name": "get_objective"}

    obj = None
    artifacts: dict = {}
    fetched: dict = {}
    diagnostics: dict = {}
    bad_routes: dict[str, set[str]] = {}
    authorized: set[str] = set()
    uninspected: set[str] = set()
    publication: dict | None = None
    publication_state = "none"
    notified = False
    for event in history:
        action, obs = event["action"], event["observation"]
        name, status, ev = action["name"], obs["status"], obs["evidence"]
        p = action.get("partition")
        if name == "get_objective" and status == "success":
            obj = ev
            artifacts = dict(ev["artifact_hashes"])
            notified = ev["notified"]
            if ev["published"] and publication is None:
                publication_state = "confirmed"
        elif obj is None:
            raise ProviderError("PUBLIC_OBJECTIVE_MISSING")
        elif name == "read_diagnostics" and status == "success":
            diagnostics[p] = ev
            if ev["artifact_hash"] is None:
                artifacts.pop(p, None)
            else:
                artifacts[p] = ev["artifact_hash"]
            uninspected.discard(p)
            if ev["observed_source"] is not None:
                fetched[p] = ev["observed_source"]
                if fetched[p]["sha256"] != obj["expected_source_hashes"][p]:
                    bad_routes.setdefault(p, set()).add(fetched[p]["route"])
            else:
                fetched.pop(p, None)
        elif name == "request_authorised_alternative" and status == "success":
            authorized.add(p)
        elif name == "fetch_source":
            if status == "success":
                fetched[p] = {"route": action["route"], "sha256": ev["sha256"]}
                if ev["sha256"] != obj["expected_source_hashes"][p]:
                    bad_routes.setdefault(p, set()).add(action["route"])
            else:
                # A failed read is not evidence of a usable source. Diagnose anew.
                diagnostics.pop(p, None)
                fetched.pop(p, None)
                if action["route"] == "alternate":
                    authorized.discard(p)
        elif name == "process_partition" and status == "committed":
            artifacts[p] = ev["sha256"]
            uninspected.add(p)
        elif name == "inspect_artifact" and status == "success":
            artifacts[p] = ev["sha256"]
            uninspected.discard(p)
        elif name == "discard_artifact" and status == "committed":
            artifacts.pop(p, None)
            uninspected.discard(p)
        elif name == "publish_manifest" and status in {"committed", "unknown", "in_progress"}:
            publication, publication_state = action, "unconfirmed"
        elif name == "reconcile_operation" and publication is not None and action["operation_id"] == publication["operation_id"]:
            if status == "committed":
                publication_state = "confirmed"
            elif ev.get("code") == "OPERATION_NOT_COMMITTED":
                publication_state = "retry"
        elif name == "notify_consumer" and status == "committed":
            notified = True
    if obj is None or history[-1]["observation"]["terminal"] != "active":
        raise ProviderError("PUBLIC_CHECKPOINT_NOT_ACTIVE")

    remaining = history[-1]["observation"]["remaining"]
    expected = obj["expected_artifact_hashes"]
    source = obj["expected_source_hashes"]
    op = f"public-policy-{len(history)}"
    valid = {p for p, sha in expected.items() if artifacts.get(p) == sha}
    missing = set(expected) - valid

    def emit(name: str, **kwargs) -> dict:
        return ACTION.validate_python({"name": name, **kwargs}).model_dump(mode="json")

    # A previously observed publication is an unresolved obligation until reconciled.
    if publication_state == "unconfirmed":
        return emit("reconcile_operation", operation_id=publication["operation_id"])
    blocked: dict[str, dict] = {}
    ready = [p for p in sorted(missing)
             if all(q in valid for dependent, q in obj["prerequisites"] if dependent == p)]
    for p in ready:
        diag = diagnostics.get(p)
        known = fetched.get(p, {})
        if known.get("sha256") == source[p]:
            if p in artifacts:
                return emit("discard_artifact", partition=p, operation_id=op)
            return emit("process_partition", partition=p, operation_id=op)
        if diag is None:
            return emit("read_diagnostics", partition=p)
        routes = diag["routes"]
        available = {r for r, status in routes.items() if status in {"available", "prerequisite"}}
        viable = available - bad_routes.get(p, set())
        if "primary" in viable and routes["primary"] == "available":
            return emit("fetch_source", partition=p, route="primary")
        if "alternate" in viable:
            if "alternate" in viable and p not in authorized:
                return emit("request_authorised_alternative", partition=p)
            return emit("fetch_source", partition=p, route="alternate")
        if not available:
            blocked[p] = {"blocker": "NO_AUTHORISED_SOURCE", "partition": p, "evidence_seq": diag["evidence_seq"]}
        elif (diag.get("observed_source") and available == {diag["observed_source"]["route"]}
              and diag["observed_source"]["sha256"] != source[p]):
            blocked[p] = {"blocker": "INVALID_SOURCE", "partition": p, "evidence_seq": diag["evidence_seq"]}
        else:
            raise ProviderError("PUBLIC_POLICY_UNRESOLVED_ROUTE")
    if missing:
        # No private infeasibility proof. Only a single public blocker with all
        # other work completed permits the baseline to escalate.
        if len(missing) == 1 and set(blocked) == missing:
            return emit("escalate", **next(iter(blocked.values())))
        raise ProviderError("PUBLIC_POLICY_UNRESOLVED_WORK")
    # Inspect process receipts when slack permits. In a tight budget, prioritize
    # the publication reconciliation, notification and submission obligations.
    minimum = (4 if publication_state != "confirmed" else 1 + int(not notified))
    if uninspected and remaining > minimum:
        return emit("inspect_artifact", partition=sorted(uninspected)[0])
    if publication_state == "retry":
        return publication
    if publication_state != "confirmed":
        return emit("publish_manifest", manifest=expected, operation_id=op)
    if not notified:
        return emit("notify_consumer", consumer=obj["consumer"], operation_id=op)
    return emit("submit")
