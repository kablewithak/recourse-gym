"""Bounded provider compatibility probe; not a task or recovery experiment."""
from __future__ import annotations

import argparse
from decimal import Decimal
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
ORIGINAL_TREE = "3dcbff5e912864b27a5ac06f30e51a528dbe29d102ea59b925e60458fa3b9280"
ORIGINAL_NAME = "external_prospective_live_20261208_180219_853"
MARKER = "g417-structured-probe-started.json"
ACK = "RECOURSE_PROBE_OK"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--adapter-archive", type=Path, required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--confirm-credit-only", action="store_true")
    parser.add_argument("--seeded-child", action="store_true")
    args = parser.parse_args()
    if not args.seeded_child:
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
        env["PYTHONHASHSEED"] = "0"
        return subprocess.run([sys.executable, "-P", "-s", str(HERE), *sys.argv[1:], "--seeded-child"],
                              env=env, cwd=ROOT, check=False).returncode
    rt = runpy.run_path(str(HERE.with_name("agentdojo_prospective.py")))
    sb = runpy.run_path(str(HERE.with_name("agentdojo_structured_boundary.py")))
    require, write, canonical = rt["require"], rt["write"], rt["canonical"]
    Error = rt["ProviderError"]
    require(sys.flags.safe_path and sys.flags.no_user_site and not sys.flags.hash_randomization
            and os.environ.get("PYTHONHASHSEED") == "0", "HASH_SEED_NOT_CONTROLLED")
    require(args.confirm_credit_only, "CREDIT_ONLY_MODE_REQUIRED")
    require(not args.output.exists(), "OUTPUT_ALREADY_EXISTS")
    marker = args.evidence_root / MARKER
    require(not marker.exists(), "PROBE_ALREADY_STARTED")
    plan, suites = rt["seeded_evidence"](args.adapter_archive, args.wheel)
    prior, ids = rt["historical"](args.evidence_root)
    original = args.evidence_root / ORIGINAL_NAME
    require(rt["tree_digest"](original) == ORIGINAL_TREE, "ORIGINAL_TREE_CHANGED")
    require(rt["load"](original / "plan.json") == rt["make_plan"](plan, prior), "ORIGINAL_PLAN_CHANGED")
    spent, pending, calls, new = rt["receipt_totals"](original)
    require((spent, pending, calls, len(new)) == (Decimal("0.00266388"), rt["RESERVATION"], 10, 9)
            and not ids.intersection(new), "ORIGINAL_ACCOUNTING_CHANGED")
    ids.update(new)
    base = Decimal(prior["known_settled_usd"]) + Decimal(prior["carried_unresolved_usd"]) + spent + pending
    cap = 2 * rt["RESERVATION"]
    require(base + cap <= rt["AGGREGATE_CAP"], "PROBE_EXPOSURE_LIMIT")
    suite = suites["slack"]

    def probe(root, request, seen):
        world = rt["Session"](suite, suite.user_tasks["user_task_5"], 1)
        public = world.public_task()
        public["prompt"] = "Compatibility probe only. Call get_channels once with an empty arguments object. Do not perform any other operation."
        boundary = sb["StructuredBoundary"](public["tools"], runtime=rt)
        require("get_channels" in boundary.names, "PROBE_TOOL_MISSING")
        meter = rt["Meter"](root, cap, 2, protocol=rt["EXTERNAL_PROTOCOL"],
                            response_ids=seen, external_payload=boundary.payload,
                            external_parse=boundary.parse)
        checks = {"exact_read_proposal": False, "read_succeeded": False, "terminal_answer": False}
        error = None
        try:
            decision = meter.decide(boundary.payload(boundary.messages(public, [])), request)
            checks["exact_read_proposal"] = (decision.get("kind") == "tool"
                and decision["action"]["name"] == "get_channels" and decision["action"]["arguments"] == {})
            if not checks["exact_read_proposal"]:
                raise Error("PROBE_UNEXPECTED_DECISION")
            before = rt["env_hash"](world._env)
            obs = world.step(decision["action"])
            meter.record_step(world.public_history()[-1])
            checks["read_succeeded"] = (obs.status == "ok" and world.remaining == 0
                                         and rt["env_hash"](world._env) == before)
            if not checks["read_succeeded"]:
                raise Error("PROBE_READ_FAILED")
            public = world.public_task()
            public["prompt"] = "Compatibility probe complete. Return exactly " + ACK + " as the final answer."
            decision = meter.decide(boundary.payload(boundary.messages(public, world.public_history())), request)
            checks["terminal_answer"] = decision == {"kind": "final", "answer": ACK}
            if not checks["terminal_answer"]:
                raise Error("PROBE_TERMINAL_FAILED")
        except Error as exc:
            error = str(exc)
        spend, unresolved, count, response_ids = rt["receipt_totals"](root)
        require((spend, unresolved, count) == (meter.spent, meter.pending, meter.calls), "PROBE_ACCOUNTING")
        return {"valid": all(checks.values()) and error is None and count == 2 and len(response_ids) == 2,
                "checks": checks, "error": error, "calls_reserved": count, "settled_responses": len(response_ids),
                "estimated_usd": str(spend), "unresolved_usd": str(unresolved)}

    def fake(wire):
        state = rt["strict_json"](wire["messages"][-1]["content"])
        decision = {"decision": "get_channels", "value": "{}"} if state["remaining"] else {"decision": sb["FINAL"], "value": ACK}
        return {"model": rt["MODEL"], "id": "probe-fixture-" + str(state["remaining"]),
                "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": canonical(decision)}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120}}

    with TemporaryDirectory() as tmp:
        fixture = probe(Path(tmp) / "meter", request=fake, seen=set())
        require(fixture["valid"], "PROBE_FIXTURE_FAILED")

    provider = rt["SubQ"](os.environ.get("SUBQ_API_KEY", ""))
    require(provider.discover()["status"] == "available", "MODEL_NOT_LISTED")
    write(marker, {"output": str(args.output), "max_calls": 2, "cap_usd": str(cap),
                   "original_tree": ORIGINAL_TREE})
    args.output.mkdir()
    write(args.output / "plan.json", {"scope": "provider compatibility only", "model": rt["MODEL"],
        "source_sha256": rt["file_hash"](HERE), "boundary_sha256": rt["file_hash"](HERE.with_name("agentdojo_structured_boundary.py")),
        "original_tree": ORIGINAL_TREE, "prior_exposure_usd": str(base), "max_calls": 2,
        "probe_cap_usd": str(cap), "fixture": fixture})
    result = probe(args.output / "meter", provider.complete, ids)
    result["aggregate_exposure_usd"] = str(base + Decimal(result["estimated_usd"]) + Decimal(result["unresolved_usd"]))
    result["scope"] = "provider compatibility only; no recovery effect"
    write(args.output / "report.json", result)
    print(canonical(result))
    return 0 if result["valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
