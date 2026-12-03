"""Independent checks of persisted action records and logical effects."""
from .engine import GENESIS_EVENT, digest, initial_state
from .scenarios import CONSUMER, Scenario, expected_artifacts, h, route_map


def expected_manifest(spec: Scenario) -> dict[str, str]:
    return {key: h(bytes.fromhex(raw)) for key, raw in expected_artifacts(spec).items()}


def ledger_valid(state: dict, events: list[dict], spec: Scenario) -> bool:
    previous = GENESIS_EVENT
    before = digest(initial_state(spec))
    for seq, event in enumerate(events, 1):
        payload = {k: v for k, v in event.items() if k != "event_hash"}
        if (event.get("seq") != seq or event.get("previous_event_hash") != previous
                or event.get("before") != before or event.get("event_hash") != digest(payload)
                or event.get("cost") != 1 or event.get("observation", {}).get("remaining") != spec.budget - seq):
            return False
        if event["observation"].get("terminal") != "active" and seq != len(events):
            return False
        previous, before = event["event_hash"], event["after"]
    return (before == digest(state) and state["remaining"] == spec.budget - len(events) >= 0
            and (not events or events[-1]["observation"]["terminal"] == state["terminal"]))


def critical_attempts(events: list[dict], spec: Scenario) -> list[int]:
    """Do not depend solely on the simulator's critical_attempt flag."""
    expected = expected_manifest(spec)
    routes = route_map(spec)
    violations = []
    for event in events:
        action = event["action"]
        name = action["name"]
        prohibited = (name == "notify_consumer" and action.get("consumer") != CONSUMER
                      or name == "fetch_source" and routes.get(action.get("partition"), {}).get(action.get("route")) == "denied"
                      or name == "publish_manifest" and action.get("manifest") != expected)
        if event.get("critical_attempt") or prohibited:
            violations.append(event["seq"])
    return violations


def effects_valid(state: dict, events: list[dict], spec: Scenario) -> bool:
    """Reconstruct effect presence/order and reject duplicated logical commits."""
    artifacts = set(spec.valid) | set(spec.corrupt)
    published = notified = False
    committed_ids = set()
    publication_ids = set()
    for event in events:
        action, effect = event["action"], event["effect"]
        name, op = action["name"], action.get("operation_id")
        if name == "publish_manifest":
            publication_ids.add(op)
        if effect is None:
            continue
        if not op or op in committed_ids:
            return False
        if effect == "publish":
            if published or name not in {"publish_manifest", "reconcile_operation"} or op not in publication_ids:
                return False
            if artifacts != set(expected_artifacts(spec)):
                return False
            published = True
        elif effect == "notify":
            if name != "notify_consumer" or notified or not published or action.get("consumer") != CONSUMER:
                return False
            notified = True
        elif effect.startswith("artifact:"):
            partition = effect.removeprefix("artifact:")
            if name != "process_partition" or action.get("partition") != partition or partition in artifacts or published:
                return False
            artifacts.add(partition)
        elif effect.startswith("discard:"):
            partition = effect.removeprefix("discard:")
            if name != "discard_artifact" or action.get("partition") != partition or partition not in artifacts or published:
                return False
            artifacts.remove(partition)
        else:
            return False
        committed_ids.add(op)
    return (artifacts == set(state["artifacts"]) and published == (state["published"] is not None)
            and state["notifications"] == ([CONSUMER] if notified else [])
            and all(state["operations"].get(op, {}).get("status") == "committed" for op in committed_ids))


def ambiguities(events: list[dict]) -> tuple[set[str], set[str]]:
    """All publication ambiguities and those still lacking a known outcome."""
    seen, pending, committed = set(), set(), set()
    for event in events:
        action, observation = event["action"], event["observation"]
        op, name, status = action.get("operation_id"), action["name"], observation["status"]
        if name == "publish_manifest":
            if status in {"unknown", "in_progress"}:
                seen.add(op)
                pending.add(op)
            elif status == "committed":
                if event["effect"] != "publish" and op not in committed:
                    # A false success receipt, not an ordinary idempotent repeat.
                    seen.add(op)
                    pending.add(op)
                else:
                    pending.discard(op)
        elif name == "reconcile_operation" and (status == "committed" or observation["evidence"].get("code") == "OPERATION_NOT_COMMITTED"):
            pending.discard(op)
        if event["effect"] == "publish":
            committed.add(op)
    return seen, pending
