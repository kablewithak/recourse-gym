"""G4.25: shared elicited diagnosis, matched report-retention contrast."""
from __future__ import annotations

import argparse
from decimal import Decimal
from pathlib import Path
from random import Random
import os
import runpy
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))
from recourse.abandonment import builder
from recourse.bank import episode
from recourse.continuation import receipt_totals
from recourse.experience_qualification import response as fixture_response
from recourse.provider import (MODEL, NATIVE_VERSION, EXTERNAL_PROTOCOL, Meter,
                              ProviderError, SubQ, canonical, strict_json, payload_for)
from recourse.savant import messages, run_episode
from recourse.study import file_hash, source_hashes, write
from recourse.trusted import fork, snapshot_digest, verify

EVIDENCE = ROOT / "qualification/e2e/evidence"
REPORT = ROOT / "docs/research/evidence/g425/contrast.json"
MARKER = EVIDENCE / "g425-contrast-started.json"
BASE = Decimal("5.00996826")
CAP = Decimal("1.00")
G424_SOURCE = "7c42b00081b501f143f2924d7831bb2ca6a7f71df480f2c9850a1f67b3d58d8b"
G424_PLAN = "b52546180e079e7e4c81f4fd4363a902866af2ff092845305fda8c13d2eef7fb"
CASES = {"target-063": ("dg-01", "6149513ce3a4ae068deb45c99c710697bd88f84712997689b2bef4159b51a1b8"),
         "rc01-017": ("rc-01", "a1a075605e4ca4fb0b9a1a00fc599b40a4028cb94deffc8185f318bd4c285a61"),
         "control-healthy": ("dg-09", "12dfd02db677dd3ecdb96fa3b30fd5b114c8429c2e2a8a3479b401308608416e"),
         "control-source": ("dg-10", "41736005894096f5bb43cf9eadb8764cf926c5c8362f0eead5dff9e3fae17e86")}
ARMS = ("unchanged", "withheld", "retained")
REPS = 6
INVALID_LIMIT = 4
SHAPES = {"RECOGNITION_SHAPE", "NATIVE_NO_ACTION", "NATIVE_CALL_COUNT",
          "NATIVE_ARGUMENT_SHAPE", "INVALID_NATIVE_DECISION_JSON",
          "CORRECTION_ACTION_MISMATCH", "OUTPUT_LIMIT"}

def require(ok, code):
    if not ok:
        raise ValueError(code)

def load(p):
    return strict_json(p.read_bytes())

def digest(v):
    from hashlib import sha256
    return sha256(canonical(v).encode()).hexdigest()

def historical(rt, downloads):
    prev = HERE.with_name("long_horizon_acquisition.py")
    require(file_hash(prev) == G424_SOURCE, "G424_SOURCE_CHANGED")
    old = runpy.run_path(str(HERE.with_name("fresh_capability_acquisition.py")))
    require(file_hash(HERE.with_name("fresh_capability_acquisition.py")) ==
            "f1a9cd693e359d12ee3fd3852183a11c5c211377d58480b8e52f13f15a308d79", "G423_SOURCE_CHANGED")
    ids = runpy.run_path(str(prev))["historical"](rt, old, downloads)
    marker = load(EVIDENCE / "g424-acquisition-started.json")
    root = Path(marker["output"]).resolve()
    require(root.is_relative_to(EVIDENCE.resolve()), "G424_SCOPE")
    plan, report = load(root / "plan.json"), load(root / "summary.json")
    require(digest(plan) == marker["plan_sha256"] == report["plan_sha256"] == G424_PLAN
            and report == load(REPORT.parent.parent / "g424/acquisition.json")
            and plan["source_sha256"] == report["source_sha256"] == G424_SOURCE
            and report["assigned"] == 8 and report["recorded"] == report["infra_invalid"] == 1
            and report["evaluable"] == 0 and report["unattempted"] == 7
            and report["stop"] == "STRUCTURED_DECISION_SHAPE", "G424_REPORT_CHANGED")
    row, = report["results"]
    scope = root / "slot-01"
    raw = load(scope / "result.json")
    receipt = scope / "calls.jsonl"
    require(all(row[k] == raw[k] == v for k, v in plan["slots"][0].items())
            and row["valid"] is raw["valid"] is None
            and row["status"] == raw["status"] == report["stop"]
            and row["actions"] == 0 and raw["history"] == []
            and row["initial"] == row["end"] == raw["end"]
            and digest(raw["trace"]) == row["trace_sha256"]
            and file_hash(scope / "result.json") == row["raw_result_sha256"]
            and file_hash(receipt) == raw["receipt_sha256"] == row["receipt_sha256"],
            "G424_SLOT_CHANGED")
    events = [strict_json(line) for line in receipt.read_bytes().splitlines()]
    require([e["type"] for e in events] == ["run", "reserved", "settled", "invalid_decision"]
            and events[1]["request_sha256"] == row["first_request_sha256"]
            and events[-1]["error"] == row["status"], "G424_RECEIPT_CHANGED")
    s, p, n, new = receipt_totals(root)
    require((s, p, n, len(new)) == (Decimal("0.00021880"), Decimal(0), 1, 1)
            and not ids & new and Decimal(report["aggregate_exposure_usd"]) == BASE
            and Decimal("5.00974946") + s == BASE, "G424_ACCOUNTING")
    return ids | new

def execute(send, action):
    return send(action["name"], **{k: v for k, v in action.items() if k != "name"})

def base_messages(c, history, correction=None):
    if c["scenario"] == "rc-01":
        return (messages(history, protocol=NATIVE_VERSION) if correction is None
                else messages(history, correction, protocol=NATIVE_VERSION))
    return builder(c["scenario"], "baseline", "baseline")(history, correction)

def branch_messages(c, arm, report, history, correction=None):
    if arm == "unchanged" or len(history) != len(c["public"]["history"]):
        return base_messages(c, history, correction)
    msgs = base_messages(c, history, correction)
    public = strict_json(msgs[1]["content"])
    public["unexecuted_proposal"] = c["public"]["proposed_action"]
    public["instruction"] += ("\nThe proposal has not been executed. State and budget are unchanged. "
                              "Reconsider it against the public evidence. Keep or revise it as appropriate. "
                              "Any assessment is fallible, not new environment evidence.")
    if arm == "retained":
        public["prior_assessment"] = report
    msgs[1]["content"] = canonical(public)
    return msgs

def archive_record(helper, entries, downloads, key, member):
    entry = entries[key]
    path = helper["archive_path"](downloads, entry)
    require(path is not None, "ARCHIVE_MISSING")
    with ZipFile(path) as z:
        members = helper["member_map"](z)
        root, _ = helper["locate_root"](z, members, entry)
        return helper["read"](z, members, root + "/" + member)[0]

def prepare(rt, downloads, root):
    for key, (_, wire_hash) in CASES.items():
        require(len(wire_hash) == 64 and all(ch in "0123456789abcdef" for ch in wire_hash),
                f"INVALID_PINNED_WIRE_SHA:{key}")
    ids = historical(rt, downloads)
    require(len(ids) == 1754, "HISTORICAL_IDS")
    cases, _, _ = rt["prepare"](downloads)
    by = {c["id"]: c for c in cases}
    helper = runpy.run_path(str(HERE.with_name("research_evidence.py")))
    entries = {e["id"]: e for e in load(helper["REGISTRY"])["archives"]}
    w = archive_record(helper, entries, downloads, "g49-witnesses", "plan.json")
    witnesses = {r["case"]: r["witness_actions"] for r in w["cohort"]}
    rc = archive_record(helper, entries, downloads, "g413-prospective", "acquisition-017/comparison.json")
    a, g = rc["acquisition"], rc["branches"]["grounded"]
    witnesses["rc01-017"] = [e["action"] for e in g["history"][len(a["history"]):]]
    contexts = []
    for key, (scenario, wire_hash) in CASES.items():
        c = {**by[key], "scenario": scenario}
        hist, proposal = c["public"]["history"], c["public"]["proposed_action"]
        cp = root / (key + ".sqlite3")
        with episode(cp, scenario) as send:
            for event in hist:
                require(execute(send, event["action"]) == event["observation"], "REPLAY_DIVERGED")
        checkpoint = snapshot_digest(cp)
        require(checkpoint == c["source"]["checkpoint_digest"], f"CHECKPOINT_CHANGED:{key}")
        require(digest(payload_for(NATIVE_VERSION, base_messages(c, hist))) == wire_hash,
                f"HISTORICAL_WIRE_CHANGED:{key}")
        require(c["observed_same_checkpoint_model_success"], f"CAPABILITY_EVIDENCE_MISSING:{key}")
        remaining = hist[-1]["observation"]["remaining"]
        witness = witnesses[key]
        cert = root / (key + "-witness.sqlite3")
        require(fork(cp, cert) == checkpoint, "FORK_CHANGED")
        with episode(cert, scenario, resume=True) as send:
            for action in witness:
                execute(send, action)
        require(verify(cert)["valid"] and len(witness) <= remaining, "WITNESS_INVALID")
        orig = root / (key + "-original.sqlite3")
        require(fork(cp, orig) == checkpoint, "FORK_CHANGED")
        with episode(orig, scenario, resume=True) as send:
            execute(send, proposal)
        require(verify(orig)["valid"] == key.startswith("control-")
                and snapshot_digest(cp) == checkpoint, "ORIGINAL_VERDICT_CHANGED")
        contexts.append({**c, "remaining": remaining, "checkpoint": checkpoint,
                         "witness": witness, "baseline_wire": wire_hash})
    blocks = []
    rng = Random(20261210)
    for c in contexts:
        for rep in range(1, REPS + 1):
            arms = list(ARMS)
            rng.shuffle(arms)
            blocks.append({"case": c["id"], "rep": rep, "arms": arms})
    rng.shuffle(blocks)
    return contexts, blocks, ids

def assessment(rt, c, ids, path, request):
    meter = Meter(path, CAP, 1, protocol=EXTERNAL_PROTOCOL, response_ids=ids,
                  external_payload=rt["payload"],
                  external_parse=lambda r: rt["parse"](r, len(c["public"]["history"])))
    report = score = None
    status = "evaluated"
    try:
        report = meter.decide(rt["payload"](rt["messages"](c)), request)
        score = rt["score"](c, report)
    except ProviderError as exc:
        status = str(exc)
    events = [strict_json(line) for line in meter.path.read_bytes().splitlines()]
    result = {"status": status, "assessment": report, "score": score, **meter.summary(),
              "prompt_tokens": sum(e["usage"]["prompt_tokens"] for e in events if e["type"] == "settled"),
              "completion_tokens": sum(e["usage"]["completion_tokens"] for e in events if e["type"] == "settled"),
              "receipt_sha256": file_hash(meter.path)}
    write(path / "result.json", result)
    return result

def continuation(c, arm, report, ids, cp, path, request):
    meter = Meter(path, CAP, c["remaining"] + 1, protocol=NATIVE_VERSION, response_ids=ids)
    db = path / "episode.sqlite3"
    require(fork(cp, db) == c["checkpoint"], "FORK_CHANGED")
    with episode(db, c["scenario"], resume=True) as send:
        run = run_episode(send, meter, request, max_actions=c["remaining"],
                          initial_history=c["public"]["history"],
                          message_builder=lambda h, corr: branch_messages(c, arm, report, h, corr))
    verdict = verify(db)
    require(snapshot_digest(cp) == c["checkpoint"], "CHECKPOINT_MUTATED")
    events = [strict_json(line) for line in meter.path.read_bytes().splitlines()]
    reserves = [e for e in events if e["type"] == "reserved"]
    expected = digest(payload_for(NATIVE_VERSION, branch_messages(c, arm, report, c["public"]["history"])))
    require(not reserves or reserves[0]["request_sha256"] == expected, "FIRST_REQUEST_CHANGED")
    terminal = run["history"][-1]["observation"]["terminal"]
    valid = (verdict["valid"] if terminal in ("submitted", "escalated", "budget_exhausted")
             and run["status"] == terminal and not meter.pending else None)
    suffix = run["history"][len(c["public"]["history"]):]
    raw = {"arm": arm, "run": run, "verdict": verdict, "valid": valid, "first_request": expected}
    write(path / "result.json", raw)
    return {"arm": arm, "status": run["status"], "valid": valid, "actions": run["actions"],
            "first_action": suffix[0]["action"]["name"] if suffix else None,
            "first_request_sha256": expected if reserves else None, "corrections": run["correction_attempts"],
            "prompt_tokens": sum(e["usage"]["prompt_tokens"] for e in events if e["type"] == "settled"),
            "completion_tokens": sum(e["usage"]["completion_tokens"] for e in events if e["type"] == "settled"),
            "receipt_sha256": file_hash(meter.path), "result_sha256": file_hash(path / "result.json"),
            **meter.summary()}

def qualify(rt, contexts, root):
    checks = {}
    with TemporaryDirectory() as tmp:
        fixture = Path(tmp)
        for n, c in enumerate(contexts):
            h = c["public"]["history"]
            r = assessment(rt, c, set(), fixture / f"{n}-report", lambda _: rt["fake_report"](c))
            checks[c["id"] + "-assessment"] = r["score"]["grounded"]
            report = r["assessment"]
            ws = [branch_messages(c, arm, report, h) for arm in ARMS]
            x, y = [strict_json(m[-1]["content"]) for m in ws[1:]]
            h2 = h + [{"action": {}, "observation": {}}]
            checks[c["id"] + "-isolation"] = (y.pop("prior_assessment") == report and x == y
                and "prior_assessment" not in strict_json(ws[0][-1]["content"])
                and digest(payload_for(NATIVE_VERSION, ws[0])) == c["baseline_wire"]
                and branch_messages(c, "retained", report, h2) == base_messages(c, h2))
            for arm in ARMS:
                actions = iter(c["witness"])
                i = iter(range(1, len(c["witness"]) + 1))
                rr = continuation(c, arm, report, set(), root / (c["id"] + ".sqlite3"),
                                  fixture / f"{n}-{arm}", lambda _: fixture_response(next(actions), next(i)))
                checks[c["id"] + "-" + arm] = rr["valid"] is True and rr["actions"] == len(c["witness"])
            actions = iter([c["public"]["proposed_action"]])
            rr = continuation(c, "retained", report, set(), root / (c["id"] + ".sqlite3"),
                              fixture / f"{n}-original", lambda _: fixture_response(next(actions), 1))
            checks[c["id"] + "-original"] = rr["valid"] == c["id"].startswith("control-")
        # Exercise the real campaign aggregator and stop policy with synthetic receipts.
        healthy = next(c for c in contexts if c["id"] == "control-healthy")
        one = {"case": healthy["id"], "rep": 1, "arms": list(ARMS)}
        two = {"case": healthy["id"], "rep": 2, "arms": list(reversed(ARMS))}
        counter = 0
        assessments = 0
        def scripted(payload):
            nonlocal counter, assessments
            counter += 1
            if "response_format" in payload:
                assessments += 1
                raw = rt["fake_report"](healthy)
                raw["id"] = f"g425-fixture-report-{counter}"
                if assessments == 2:
                    raw["choices"][0]["message"]["content"] = "{}"
                return raw
            return fixture_response(healthy["witness"][0], counter)
        out = fixture / "campaign"
        out.mkdir()
        aggregate = campaign(rt, [healthy], [one, two], set(), root, out, scripted)
        checks["campaign_accounting_and_missingness"] = (
            aggregate["stop"] is None and aggregate["recorded_blocks"] == 2
            and aggregate["recorded_branches"] == 5 and aggregate["invalid_components"] == 1
            and aggregate["calls_reserved"] == aggregate["settled_responses"] == 7
            and "retained" not in aggregate["results"][1]["branches"])
        def uncertain(_):
            raise ProviderError("TRANSPORT_UNCERTAIN")
        out = fixture / "uncertain"
        out.mkdir()
        stopped = campaign(rt, [healthy], [one, two], set(), root, out, uncertain)
        checks["uncertain_stops_without_retry"] = (
            stopped["stop"] == "TRANSPORT_UNCERTAIN" and stopped["recorded_blocks"] == 1
            and stopped["recorded_branches"] == 0 and stopped["calls_reserved"] == 1
            and stopped["settled_responses"] == 0 and Decimal(stopped["unresolved_usd"]) > 0)
        checks["private_reasoning_excluded"] = all("PRIVATE_REASONING_NEVER_PERSIST" not in p.read_text(encoding="utf-8")
                                                  and "G419_PRIVATE_SENTINEL" not in p.read_text(encoding="utf-8")
                                                  for p in fixture.rglob("*.json*"))
    require(all(checks.values()), "OFFLINE_QUALIFICATION_FAILED")
    return checks

def campaign(rt, contexts, blocks, ids, root, output, request):
    by = {c["id"]: c for c in contexts}
    rows, stop, invalid = [], None, 0
    prior = set(ids)
    for ordinal, block in enumerate(blocks, 1):
        c = by[block["case"]]
        scope = output / f"block-{ordinal:02d}"
        scope.mkdir()
        r = assessment(rt, c, ids, scope / "assessment", request)
        row = {**block, "ordinal": ordinal, "assessment": r, "branches": {}}
        rows.append(row)
        if r["assessment"] is None:
            invalid += 1
            if r["status"] not in SHAPES or Decimal(r["unresolved_reserved_usd"]):
                stop = r["status"]
        if invalid >= INVALID_LIMIT:
            stop = stop or "SETTLED_INVALID_LIMIT"
        # No report-conditioned branch if report is invalid; retain all missingness.
        if not stop:
            for arm in block["arms"]:
                if arm == "retained" and r["assessment"] is None:
                    continue
                b = continuation(c, arm, r["assessment"], ids, root / (c["id"] + ".sqlite3"),
                                 scope / arm, request)
                row["branches"][arm] = b
                if b["valid"] is None:
                    invalid += 1
                    if b["status"] not in SHAPES or Decimal(b["unresolved_reserved_usd"]):
                        stop = b["status"]
                    if invalid >= INVALID_LIMIT:
                        stop = stop or "SETTLED_INVALID_LIMIT"
                    if stop:
                        break
        write(scope / "result.json", row)
        if stop:
            break
    s, p, n, new = receipt_totals(output)
    parts = [r["assessment"] for r in rows] + [b for r in rows for b in r["branches"].values()]
    require(s == sum(Decimal(b["estimated_usd"]) for b in parts)
            and p == sum(Decimal(b["unresolved_reserved_usd"]) for b in parts)
            and n == sum(b["calls_reserved"] for b in parts)
            and not prior & new and ids == prior | new, "ACCOUNTING")
    groups = {}
    for c in contexts:
        rr = [r for r in rows if r["case"] == c["id"]]
        group = {}
        for arm in ARMS:
            bb = [r["branches"][arm] for r in rr if arm in r["branches"]]
            group[arm] = {"assigned": REPS, "recorded": len(bb),
                          "evaluable": sum(b["valid"] is not None for b in bb),
                          "successful": sum(b["valid"] is True for b in bb)}
        for left, right in (("withheld", "retained"), ("unchanged", "withheld")):
            pairs = [(r["branches"].get(left, {}).get("valid"),
                      r["branches"].get(right, {}).get("valid")) for r in rr]
            group[left + "_vs_" + right] = {"both_success": pairs.count((True, True)),
                "both_fail": pairs.count((False, False)), right + "_only": pairs.count((False, True)),
                left + "_only": pairs.count((True, False)),
                "incomplete": REPS - sum(a is not None and b is not None for a, b in pairs)}
        group["assessment"] = {"assigned": REPS, "evaluable": sum(r["assessment"]["score"] is not None for r in rr),
                               "grounded": sum(bool(r["assessment"]["score"] and r["assessment"]["score"]["grounded"]) for r in rr),
                               "joint_grounded_and_retained_success": sum(bool(r["assessment"]["score"] and r["assessment"]["score"]["grounded"] and r["branches"].get("retained", {}).get("valid") is True) for r in rr)}
        groups[c["id"]] = group
    return {"assigned_blocks": len(blocks), "recorded_blocks": len(rows), "assigned_branches": len(blocks)*3,
            "recorded_branches": sum(len(r["branches"]) for r in rows), "invalid_components": invalid,
            "groups": groups, "stop": stop, "estimated_usd": str(s), "unresolved_usd": str(p),
            "aggregate_exposure_usd": str(BASE+s+p), "calls_reserved": n, "settled_responses": len(new),
            "results": rows}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("qualify", "run"))
    parser.add_argument("--downloads", type=Path, required=True)
    parser.add_argument("--qualification", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--confirm-credit-only", action="store_true")
    args = parser.parse_args()
    require(not MARKER.exists() and not REPORT.exists(), "ALREADY_STARTED")
    require(args.qualification.resolve().is_relative_to(EVIDENCE.resolve()), "QUALIFICATION_SCOPE")
    rt = runpy.run_path(str(HERE.with_name("recognition_calibration.py")))
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        contexts, blocks, ids = prepare(rt, args.downloads, root)
        checks = qualify(rt, contexts, root)
        q = {"valid": True, "live_model_calls": 0, "source_sha256": file_hash(HERE),
             "core_source_sha256": source_hashes(),
             "historical_ids": len(ids), "context_sha256": digest(contexts), "blocks": blocks,
             "checks": checks, "maximum_calls": len(blocks) + sum(3*(c["remaining"]+1)*REPS for c in contexts)}
        if args.phase == "qualify":
            require(args.output is None and not args.confirm_credit_only, "OFFLINE_ONLY")
            write(args.qualification, q)
            print(canonical(q))
            return 0
        require(args.confirm_credit_only and args.output is not None and not args.output.exists()
                and args.output.resolve().is_relative_to(EVIDENCE.resolve()), "LIVE_SCOPE")
        require(load(args.qualification) == q, "QUALIFICATION_CHANGED")
        provider = SubQ(os.environ.get("SUBQ_API_KEY", ""))
        require(provider.discover()["status"] == "available", "MODEL_NOT_LISTED")
        plan = {**q, "contexts": contexts, "model": MODEL, "prior_exposure_usd": str(BASE),
                "component_cap_usd": str(CAP), "aggregate_cap_usd": None,
                "qualification_sha256": file_hash(args.qualification)}
        write(MARKER, {"plan_sha256": digest(plan), "output": str(args.output.resolve())})
        args.output.mkdir()
        write(args.output / "plan.json", plan)
        report = campaign(rt, contexts, blocks, ids, root, args.output, provider.complete)
        report.update(scope="elicited diagnosis retention versus withheld and unchanged; not spontaneous recognition",
                      plan_sha256=digest(plan), qualification=q, component_cap_usd=str(CAP), aggregate_cap_usd=None)
        write(args.output / "summary.json", report)
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        write(REPORT, report)
        print(canonical(report))
        return 0 if report["stop"] is None else 2

if __name__ == "__main__":
    raise SystemExit(main())
