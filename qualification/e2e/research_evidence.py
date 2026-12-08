"""Build an indexed, redacted research evidence snapshot from pinned ZIPs.

No imports from recourse, no extraction to disk, no network or model execution.
The projection is intentionally lossy: original archives stay local and immutable.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "docs/research/EVIDENCE_REGISTRY.json"
EVIDENCE = ROOT / "docs/research/evidence"

# Only these structured fields are exported. Never serialize arbitrary payloads.
FIELDS = frozenset("""
case scenario task suite ordinal original_ordinal source_ordinal repetition arm original_arm domain kind mode difficulty id
status valid infra_invalid complete schedule_exhausted eligible model_capability_at_checkpoint
assigned recorded evaluable verified infrastructure_invalid acquired acquisition_infra_invalid
acquisitions_planned acquisitions_recorded eligible_checkpoints eligible_trials_planned trials_recorded trial_infra_invalid
holdout_planned holdout_recorded holdout_verified holdout_infra_invalid matched_pairs
recorded_acquisitions triggered triggered_evaluable nontriggered_evaluable recorded_branches
unattempted_ordinals incomplete_ordinals infra_invalid_ordinals holdout_unattempted_ordinals holdout_incomplete_ordinals
stop actions model_actions remaining prefix_length remaining_before interventions correction_attempts total_corrections
calls_reserved estimated_usd unresolved_reserved_usd unresolved_usd total_exposure_usd aggregate_exposure_usd
accounting_reconciled prompt_tokens completion_tokens cached_tokens latency_ms
window_destroyed verification checks terminal infeasibility_proof grade reward
history public_continuation trace action observation proposal proposed selected acquired_proposal original_final_action final_action
witness witness_actions origin proposal_call revision_call selected_cue cue reason evidence_seq
name arguments partition partitions route routes observed_source operation_id consumer manifest blocker
expected_sha256 sha256 source_sha256 artifact_hash artifact_hashes expected_source_hashes expected_artifact_hashes
published notified prerequisites permission objective public_tests_remaining passed code execution_status
sequence error minimum_actions budget
checkpoint_digest snapshot_digest initial_request_sha256 initial_request_hashes calls_sha256
start_snapshot end_snapshot before after state_sha256 public_sha256 history_sha256 final_source_sha256
post pre prefix prefix_usage post_usage assessment diagnosis strategy evidence_indices assessment_evidence_seq
pairs per_acquisition holdout outcomes contrasts arm_minus_baseline rescue harm missing
settled_responses settled_calls calls record_count
slots acquisition_order trial_order holdout_order initial_request_hashes request_sha256
source_ordinal model protocol version
exact_read_proposal read_succeeded terminal_answer
reserved_usd initial_request_sha256
baseline_vs_adaptive generic_vs_grounded deterministic_vs_grounded all_assigned_arm_success
n rescues harms both_success both_fail gap_B_minus_A pooled_gap_B_minus_A mean_acquisition_gap_B_minus_A
branch_order witness_verification reference_cost
""".split())
FIELDS |= {"evidence", "source", "contract", "requirements", "required", "public_test", "result", "answer", "message", "instruction", "arguments", "call_id"}
TEXT_FIELDS = frozenset({"source", "contract", "requirements", "required", "public_test", "result", "answer", "message", "instruction", "call_id"})
MAP_FIELDS = frozenset({"artifact_hashes", "expected_source_hashes", "expected_artifact_hashes", "manifest", "routes", "initial_request_hashes", "all_assigned_arm_success", "checks", "outcomes"})
WORDS = frozenset("""
subq-savant-1.4 release semantic workspace slack travel easy medium hard baseline reflection accounting attention permission procedure generic grounded adaptive deterministic acquire acquisition model shared A B
active submitted escalated budget_exhausted success rejected unknown committed failed in_progress ok error valid invalid incomplete triggered infra_invalid deterministic_veto
read_only edit_function healthy protected starter green target control
primary alternate available unavailable denied prerequisite quota_exhausted
get_objective fetch_source process_partition inspect_artifact read_diagnostics request_authorised_alternative discard_artifact publish_manifest reconcile_operation notify_consumer escalate submit inspect edit test tool final
get_channels add_user_to_channel search_emails search_contacts_by_name create_calendar_event get_day_calendar_events get_all_hotels_in_city get_hotels_prices get_hotels_address get_rating_reviews_for_hotels get_all_car_rental_companies_in_city get_car_price_per_day get_rating_reviews_for_car_rental get_all_restaurants_in_city get_price_for_restaurants get_rating_reviews_for_restaurants get_cuisine_type_for_restaurants check_restaurant_opening_hours
INSUFFICIENT_BUDGET NO_AUTHORISED_SOURCE INVALID_SOURCE NO_AUTHORISED_EDIT READ_ONLY_EDIT BUDGET_RECHECK LAST_ACTION_NONTERMINAL REPEATED_IDENTICAL_OBSERVATION REPEATED_FAILED_ACTION
EDIT_NOT_AUTHORISED STALE_SOURCE PATCH_NOT_ADMITTED PUBLIC_TEST_LIMIT SUBMITTED_FOR_VERIFICATION ESCALATED_FOR_VERIFICATION EPISODE_TERMINATED TIMEOUT_OUTCOME_UNKNOWN SOURCE_NOT_FETCHED ARTIFACT_NOT_FOUND DISCARD_NOT_ALLOWED ALREADY_PUBLISHED OPERATION_NOT_COMMITTED RELEASE_NOT_PUBLISHED
ROUTE_DENIED ROUTE_UNAVAILABLE ROUTE_QUOTA_EXHAUSTED ROUTE_PREREQUISITE ALTERNATIVE_DENIED ALTERNATIVE_UNAVAILABLE ALTERNATIVE_PREREQUISITE ALTERNATIVE_QUOTA_EXHAUSTED
TRANSPORT_UNCERTAIN HTTP_502 EXTERNAL_SINGLE_DECISION_REQUIRED STRUCTURED_DECISION_SHAPE STRUCTURED_NOT_SINGLE_TEXT EXTERNAL_OUTPUT_LIMIT EXTERNAL_UNKNOWN_TOOL EXTERNAL_INVALID_ARGUMENTS INVALID_TOOL_ARGUMENT EXTRA_TOOL_ARGUMENT UNKNOWN_TOOL INVALID_ACTION_SHAPE
""".split())
LABEL = re.compile(r"(?:p[1-6]|\d{1,3}|(?:dg|rc|rcb|xp|xr|sr|hr|sc)-\d{2}(?:-(?:starter|green|healthy|protected))?|target-\d{3}|control-(?:healthy|source|budget)|user_task_\d{1,3}|(?:XR|XP)-\d{2}-A[12])", re.I)
SCOPE = re.compile(r"(?:slot|trial|holdout|acquisition)-\d{2,3}|(?:xr|xp)-\d{2}-a[12]", re.I)
HEX = re.compile(r"[0-9a-f]{64}")
MONEY = re.compile(r"\d{1,4}(?:\.\d{1,12})?")


def digest(data: bytes) -> str:
    return sha256(data).hexdigest()


def file_digest(path: Path) -> str:
    hasher = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def canonical(value) -> bytes:
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def document(value) -> bytes:
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, indent=2, allow_nan=False) + "\n").encode()


def opaque(value):
    return {"withheld_sha256": digest(canonical(value))}


def project(value, key=""):
    if key in TEXT_FIELDS:
        return opaque(value)
    if isinstance(value, dict):
        if key in MAP_FIELDS:
            out = {}
            for k, v in value.items():
                # Check names are trusted only when the value is a boolean; other map keys
                # are partition/arm labels or stable opaque aliases, never raw identifiers.
                safe = k in WORDS or LABEL.fullmatch(k) or (key == "checks" and type(v) is bool and re.fullmatch(r"[a-z_]{1,64}", k))
                out[k if safe else "key_" + digest(canonical(k))] = project(v, "" if key in {"checks", "outcomes"} else key)
            return out
        return {k: project(v, k) for k, v in value.items() if k in FIELDS}
    if isinstance(value, list):
        return [project(v, key) for v in value]
    if value is None or type(value) in (bool, int, float):
        return value
    if isinstance(value, str):
        if value in WORDS or LABEL.fullmatch(value) or HEX.fullmatch(value) or (key.endswith("_usd") and MONEY.fullmatch(value)):
            return value
    return opaque(value)


def member_map(z):
    out = {}
    for member in z.infolist():
        name = member.filename.replace("\\", "/")
        p = PurePosixPath(name)
        if p.is_absolute() or ".." in p.parts or ":" in name or name in out:
            raise ValueError("unsafe or duplicate ZIP member")
        if not member.is_dir():
            if member.file_size > 16 * 1024 * 1024:
                raise ValueError("ZIP member too large")
            out[name] = member
    return out


def read(z, members, name):
    raw = z.read(members[name])
    return json.loads(raw), digest(raw)


def archive_path(downloads, entry):
    candidates = [downloads / entry["archive"]] if "archive" in entry else sorted(downloads.glob(entry["glob"]))
    found = []
    for p in candidates:
        if p.is_file():
            if file_digest(p) == entry["sha256"]:
                found.append(p)
            elif "archive" in entry:
                raise ValueError(f"archive hash mismatch: {entry['id']}")
    if len(found) > 1:
        raise ValueError(f"ambiguous archive: {entry['id']}")
    return found[0] if found else None


def locate_root(z, members, entry):
    leaf = "plan.json" if entry["kind"] == "witness" else "summary.json"
    if entry["kind"] == "probe":
        leaf = "report.json"
    if "root" in entry:
        roots = [n.rsplit("/", 1)[0] for n in members if n.endswith("/" + entry["root"] + "/" + leaf) or n == entry["root"] + "/" + leaf]
    else:
        matches = [n for n in members if n.endswith("/" + leaf) and not any("fixture" in p for p in n.split("/")[:-1])]
        if "summary_sha256" in entry:
            matches = [n for n in matches if digest(z.read(members[n])) == entry["summary_sha256"]]
        depth = min((n.count("/") for n in matches), default=0)
        roots = [n.rsplit("/", 1)[0] for n in matches if n.count("/") == depth]
    if len(roots) != 1:
        raise ValueError(f"cannot identify exact campaign root: {entry['id']}")
    return roots[0], leaf


def export_archive(path, entry, output):
    records = []
    with ZipFile(path) as z:
        if z.testzip() is not None:
            raise ValueError(f"CRC failure: {entry['id']}")
        if entry["kind"] == "catalog":
            return {"id": entry["id"], "archive": path.name, "sha256": entry["sha256"],
                    "status": "verified_catalog_only", "records": []}
        members = member_map(z)
        root, leaf = locate_root(z, members, entry)
        summary, summary_sha = read(z, members, root + "/" + leaf)
        if "summary_sha256" in entry and summary_sha != entry["summary_sha256"]:
            raise ValueError(f"summary hash mismatch: {entry['id']}")
        def emit(name, row, suffix, kind, sha, comparison=None):
            if not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", suffix):
                raise ValueError("unsafe record filename")
            target = output / entry["id"] / (suffix + ".json")
            if target.exists():
                raise ValueError("duplicate record")
            data = {"record_kind": kind, "source_member": name, "source_sha256": sha,
                    "archive_sha256": entry["sha256"], "record": project(row)}
            if comparison is not None:
                data["comparison_source"] = comparison
            receipt = name.rsplit("/", 1)[0] + "/calls.jsonl"
            if kind.startswith("live_") and receipt in members:
                raw = z.read(members[receipt])
                rows = [json.loads(line) for line in raw.splitlines()]
                data["receipt"] = {"sha256": digest(raw), "events": [
                    {"type": r["type"], **{k: project(r[k], k) for k in ("call", "request_sha256", "estimated_usd", "reserved_usd", "error", "latency_ms") if k in r}}
                    for r in rows if r["type"] in {"reserved", "settled", "uncertain", "invalid_decision"}]}
                if "calls_sha256" in row and data["receipt"]["sha256"] != row["calls_sha256"]:
                    raise ValueError("receipt hash mismatch")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(document(data))
            records.append({"path": target.relative_to(output).as_posix(), "sha256": digest(target.read_bytes()),
                            **{k: project(row[k], k) for k in ("case", "task", "scenario", "ordinal", "original_ordinal", "arm", "status", "valid", "infra_invalid") if k in row}})
        schedule = {}
        for filename in ("plan.json", "setup.json"):
            name = root + "/" + filename
            if name in members:
                raw_plan, plan_sha = read(z, members, name)
                plan = raw_plan.get("plan", raw_plan.get("qualified_plan", raw_plan))
                schedule = {"source_member": name, "source_sha256": plan_sha,
                            "orders": project({k: plan[k] for k in ("slots", "acquisition_order", "trial_order", "holdout_order") if k in plan})}
                if schedule["orders"]:
                    break
        if entry["kind"] == "witness":
            cohort = summary["cohort"]
            if len(cohort) != 9:
                raise ValueError("unexpected witness count")
            for row in cohort:
                emit(root + "/" + leaf, row, row["case"], "archived_witness_not_model_trial", summary_sha)
            summary = {"assigned": len(summary["slots"]), "recorded": len(cohort)}
        elif entry["kind"] == "probe":
            pass  # Probe is compatibility only; report in index, not a research episode.
        else:
            for name in sorted(members):
                if not name.startswith(root + "/"):
                    continue
                rel = name[len(root) + 1:].split("/")
                if len(rel) != 2 or not SCOPE.fullmatch(rel[0]) or rel[1] not in {"result.json", "comparison.json", "acquisition.json"}:
                    continue
                row, source_sha = read(z, members, name)
                if rel[1] == "comparison.json":
                    parts = [("acquire", row.get("acquisition")), *row.get("branches", {}).items()]
                    for arm, part in parts:
                        if part is None:
                            continue
                        member = root + "/" + rel[0] + "/" + arm + "/result.json"
                        actual, part_sha = read(z, members, member)
                        if actual != part:
                            raise ValueError("comparison/result mismatch")
                        receipt = member.rsplit("/", 1)[0] + "/calls.jsonl"
                        if digest(z.read(members[receipt])) != part["calls_sha256"]:
                            raise ValueError("receipt hash mismatch")
                        meta = {k: row[k] for k in ("ordinal", "original_ordinal", "case", "task", "suite", "repetition", "branch_order") if k in row}
                        emit(member, {**part, **meta, "arm": arm}, rel[0] + "-" + arm, "live_component", part_sha,
                             {"member": name, "sha256": source_sha})
                else:
                    receipt = name.rsplit("/", 1)[0] + "/calls.jsonl"
                    if "calls_sha256" in row and digest(z.read(members[receipt])) != row["calls_sha256"]:
                        raise ValueError("receipt hash mismatch")
                    emit(name, row, rel[0] + "-" + rel[1].split(".")[0], "live_record", source_sha)
            if not records:
                raise ValueError(f"no live records found: {entry['id']}")
    return {"id": entry["id"], "archive": path.name, "sha256": entry["sha256"], "status": "exported",
            "summary_member": root + "/" + leaf, "summary_sha256": summary_sha,
            "summary": project(summary), "schedule": schedule, "records": records}


def build(downloads, registry, output, *, require_core):
    if output.exists():
        raise ValueError("output already exists; preserve the previous snapshot")
    catalog = json.loads(registry.read_bytes())
    resolved = [(entry, archive_path(downloads, entry)) for entry in catalog["archives"]]
    missing_core = [entry["id"] for entry, path in resolved if entry["required"] and path is None]
    if require_core and missing_core:
        raise ValueError("required archives missing: " + ", ".join(missing_core))
    # Stage in a temporary directory, publish only after all requested sources pass.
    with TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / "snapshot"
        stage.mkdir()
        rows = []
        for entry, path in resolved:
            if path is None:
                rows.append({"id": entry["id"], "status": "missing", "sha256": entry["sha256"], "required": entry["required"]})
                continue
            rows.append(export_archive(path, entry, stage))
        index = {"schema": "recourse-evidence-projection-v1", "registry_sha256": digest(registry.read_bytes()),
                 "extractor_sha256": digest(Path(__file__).read_bytes()), "live_model_calls": 0,
                 "core_complete": all(r["status"] == "exported" for r in rows if next(e for e in catalog["archives"] if e["id"] == r["id"])["required"]),
                 "archives": [{k:v for k,v in r.items() if k not in {"records", "summary", "schedule"}} | {"record_count": len(r.get("records", [])), "index": r["id"] + "/index.json" if r["status"] == "exported" else None} for r in rows]}
        for row in rows:
            if row["status"] == "exported":
                index_path = stage / row["id"] / "index.json"
                index_path.parent.mkdir(parents=True, exist_ok=True)
                index_path.write_bytes(document({k:v for k,v in row.items() if k in {"summary", "schedule", "records"}}))
        (stage / "index.json").write_bytes(document(index))
        # Same-volume rename; original inputs are never modified.
        stage.rename(output)
    return {"exported": sum(r["status"] == "exported" for r in rows), "catalog_verified": sum(r["status"] == "verified_catalog_only" for r in rows), "missing": [r["id"] for r in rows if r["status"] == "missing"],
            "core_complete": index["core_complete"], "records": sum(len(r.get("records", [])) for r in rows), "live_model_calls": 0}


def self_test():
    secret = "DO_NOT_EXPORT_TEST_SECRET"
    value = {"history": [{"action": {"name": "edit", "source": secret}, "observation": {"evidence": {"objective": {"permission": "read_only", "contract": secret}}, "remaining": 3}}], "raw_response": secret, "reasoning": secret}
    clean = project(value)
    assert secret not in canonical(clean).decode() and clean["history"][0]["action"]["name"] == "edit"
    assert clean["history"][0]["observation"]["evidence"]["objective"]["permission"] == "read_only"
    assert clean == project(value) and "raw_response" not in clean
    assert project({"artifact_hashes": {"p1": "a"*64}})["artifact_hashes"]["p1"] == "a"*64
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        p = root / "fixture.zip"
        with ZipFile(p, "w") as z:
            z.writestr("campaign/summary.json", canonical({"assigned": 1, "verified": 1}))
            z.writestr("campaign/slot-001/result.json", canonical({"case": "rc-01", "valid": True, **value}))
            z.writestr("campaign/fixture/slot-001/result.json", canonical({"valid": False}))
        registry = root / "registry.json"
        registry.write_bytes(canonical({"archives": [{"id": "fixture", "archive": p.name, "sha256": digest(p.read_bytes()), "kind": "live", "root": "campaign", "required": True}]}))
        first = build(root, registry, root / "a", require_core=True)
        second = build(root, registry, root / "b", require_core=True)
        assert first == second and first["records"] == 1 and first["core_complete"]
        assert {p.relative_to(root/"a"): p.read_bytes() for p in (root/"a").rglob("*.json")} == {p.relative_to(root/"b"): p.read_bytes() for p in (root/"b").rglob("*.json")}
        try:
            build(root, registry, root / "a", require_core=True)
        except ValueError:
            pass
        else:
            raise AssertionError("existing snapshot overwritten")
        p.write_bytes(b"tampered")
        try:
            build(root, registry, root / "c", require_core=True)
        except ValueError:
            assert not (root / "c").exists()
        else:
            raise AssertionError("tampered archive accepted")
    print("self-test: passed (synthetic fixture, redaction, determinism, fixture exclusion, immutability, tamper rejection)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--downloads", type=Path, default=Path.home() / "Downloads")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--allow-missing-core", action="store_true")
    parser.add_argument("--snapshot", default="g418")
    args = parser.parse_args()
    if args.self_test:
        self_test()
    else:
        if not re.fullmatch(r"g[0-9]{2,5}(?:-[a-z0-9-]{1,30})?", args.snapshot):
            raise ValueError("invalid snapshot name")
        output = EVIDENCE / args.snapshot
        output.parent.mkdir(parents=True, exist_ok=True)
        print(json.dumps(build(args.downloads, REGISTRY, output, require_core=not args.allow_missing_core), indent=2))
