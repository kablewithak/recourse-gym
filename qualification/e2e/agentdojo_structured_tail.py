"""Finish only structured pilot ordinals 9–12, preserving both prefixes.

The wire and experiment are unchanged. A settled acquisition parser failure
may end that slot without aborting unrelated tasks; it stays infrastructure-invalid.
All branch failures and other infrastructure stops retain the original policy.
"""
from __future__ import annotations

import argparse
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
PARENT = HERE.with_name("agentdojo_structured_continuation.py")
PARENT_SHA = "05408200df3aeb084755fdeeeaaf8dabe0bed28b57c2a7a81334b30c778a8ada"
PREFIX_NAME = "external_structured_live_20261208_214752_152"
PREFIX_TREE = "3b3900f21c380ede14e514f1123546497952c3e19fb62f4287b81b1513d7591b"
MARKER = "g417-structured-tail-started.json"
ERROR = "STRUCTURED_DECISION_SHAPE"


def isolated_shape(arm, result, rows, pending):
    return (arm == "acquire" and result["status"] == ERROR
            and result["infra_invalid"] is True and not result["valid"]
            and pending == 0 and Decimal(result["unresolved_reserved_usd"]) == 0
            and len(rows) >= 3 and rows[-1]["type"] == "invalid_decision"
            and rows[-1]["error"] == ERROR and rows[-2]["type"] == "settled"
            and rows[-2]["call"] == rows[-1]["call"] == result["calls_reserved"])


def controller(rt, parent, sb):
    _, Base, Fixture = parent["make_controller"](rt, sb)

    class Campaign(Base):
        def part(self, world, path, arm, shared=None, fixture=None):
            result = super().part(world, path, arm, shared, fixture)
            if self.stop == ERROR:
                rows = [rt["strict_json"](line) for line in (path / "calls.jsonl").read_bytes().splitlines()]
                if isolated_shape(arm, result, rows, self.pending):
                    self.stop = None
            return result

    return Campaign, Fixture


def prepare(rt, parent, args):
    require = rt["require"]
    plan, suites, ids = parent["prepare"](rt, args)
    prefix = args.evidence_root / PREFIX_NAME
    require(rt["tree_digest"](prefix) == PREFIX_TREE, "STRUCTURED_PREFIX_CHANGED")
    require(rt["load"](prefix / "plan.json") == plan, "STRUCTURED_PLAN_CHANGED")
    summary = rt["load"](prefix / "summary.json")
    require((summary["assigned"], summary["recorded"], summary["evaluable"],
             summary["triggered_evaluable"], summary["stop"]) == (7, 3, 2, 0, ERROR),
            "STRUCTURED_PREFIX_STATUS")
    require(all(v == 2 for v in summary["all_assigned_arm_success"].values()), "PREFIX_UTILITY_CHANGED")
    spent, pending, calls, new = rt["receipt_totals"](prefix)
    require((spent, pending, calls, len(new)) == (Decimal("0.00599660"), Decimal(0), 12, 12)
            and not ids.intersection(new), "PREFIX_ACCOUNTING_CHANGED")
    ids.update(new)
    prior = plan["prior"]
    prior["known_settled_usd"] = str(Decimal(prior["known_settled_usd"]) + spent)
    prior["known_response_ids"] = len(ids)
    require((Decimal(prior["known_settled_usd"]), Decimal(prior["carried_unresolved_usd"]), len(ids))
            == (Decimal("0.70048044"), Decimal("3.8486016"), 1690), "TOTAL_CHANGED")
    plan["slots"] = plan["slots"][3:]
    require([s["original_ordinal"] for s in plan["slots"]] == list(range(9, 13)), "TAIL_ORDINALS")
    plan.update({"structured_prefix_tree": PREFIX_TREE, "structured_prefix_recorded": 3,
                 "structured_prefix_evaluable": 2, "structured_prefix_success": 2,
                 "tail_source_sha256": rt["file_hash"](HERE),
                 "stop_amendment": "settled-acquisition-shape-invalid-no-retry-v1"})
    return plan, suites, ids


def qualify(rt, parent, sb, plan, suites, ids, output):
    Campaign, Fixture = controller(rt, parent, sb)
    short = {**plan, "slots": [
        {"suite": "slack", "task": "user_task_7", "branch_order": list(rt["ARMS"])},
        {"suite": "workspace", "task": "user_task_14", "branch_order": list(rt["ARMS"])}]}

    class Broken(Fixture):
        def for_part(self, world, arm):
            respond = super().for_part(world, arm)
            def request(wire):
                raw = respond(wire)
                if world._task.ID == "user_task_7":
                    raw["choices"][0]["message"]["content"] = "{"
                return raw
            return request

    root = output / "shape"
    root.mkdir()
    summary = Campaign(short, ids, root, None).run(suites, Broken())
    first = rt["load"](root / "slot-01" / "comparison.json")["acquisition"]
    second = rt["load"](root / "slot-02" / "comparison.json")["acquisition"]
    rows = [rt["strict_json"](line) for line in (root / "slot-01" / "acquire" / "calls.jsonl").read_bytes().splitlines()]

    class Uncertain(Fixture):
        def for_part(self, world, arm):
            def request(_):
                raise rt["ProviderError"]("TRANSPORT_UNCERTAIN")
            return request

    transport = output / "transport"
    transport.mkdir()
    stopped = Campaign(short, ids, transport, None).run(suites, Uncertain())
    checks = {
        "tail_ordinals": [s["original_ordinal"] for s in plan["slots"]] == list(range(9, 13)),
        "shape_invalid_preserved": first["infra_invalid"] and first["status"] == ERROR and not first["valid"],
        "independent_slot_continues": summary["recorded"] == 2 and second["valid"] and summary["evaluable"] == 1,
        "no_retry": first["calls_reserved"] == 1 and first["actions"] == 0,
        "settled_accounting": summary["accounting_reconciled"] and Decimal(summary["unresolved_usd"]) == 0,
        "not_complete_with_missing": not summary["complete"] and summary["stop"] is None,
        "branch_failure_not_waived": not isolated_shape("grounded", first, rows, Decimal(0)),
        "pending_not_waived": not isolated_shape("acquire", first, rows, rt["RESERVATION"]),
        "transport_stops": stopped["recorded"] == 1 and stopped["stop"] == "TRANSPORT_UNCERTAIN"
            and Decimal(stopped["unresolved_usd"]) == rt["RESERVATION"],
    }
    return {"valid": all(checks.values()), "checks": checks, "live_model_calls": 0,
            "plan_sha256": rt["file_hash"](output / "plan.json")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("qualify", "run"))
    for name in ("wheel", "adapter-archive", "evidence-root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--qualification", type=Path)
    parser.add_argument("--qualification-sha256")
    parser.add_argument("--confirm-credit-only", action="store_true")
    parser.add_argument("--seeded-child", action="store_true")
    args = parser.parse_args()
    if not args.seeded_child:
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
        env["PYTHONHASHSEED"] = "0"
        return subprocess.run([sys.executable, "-P", "-s", str(HERE), *sys.argv[1:], "--seeded-child"],
                              env=env, cwd=ROOT, check=False).returncode
    if sha256(PARENT.read_bytes()).hexdigest() != PARENT_SHA:
        raise ValueError("PARENT_SOURCE_CHANGED")
    parent = runpy.run_path(str(PARENT))
    for name, expected in (("agentdojo_prospective.py", parent["RUNNER_SHA"]),
                           ("agentdojo_structured_boundary.py", parent["BOUNDARY_SHA"]),
                           ("agentdojo_structured_probe.py", parent["PROBE_SHA"])):
        if sha256(HERE.with_name(name).read_bytes()).hexdigest() != expected:
            raise ValueError("QUALIFIED_SOURCE_CHANGED")
    rt = runpy.run_path(str(HERE.with_name("agentdojo_prospective.py")))
    sb = runpy.run_path(str(HERE.with_name("agentdojo_structured_boundary.py")))
    require, write = rt["require"], rt["write"]
    require(sys.flags.safe_path and sys.flags.no_user_site and not sys.flags.hash_randomization
            and os.environ.get("PYTHONHASHSEED") == "0", "HASH_SEED_NOT_CONTROLLED")
    require(not args.output.exists(), "OUTPUT_ALREADY_EXISTS")
    plan, suites, ids = prepare(rt, parent, args)
    marker = args.evidence_root / MARKER
    require(not marker.exists(), "TAIL_ALREADY_STARTED")
    if args.phase == "qualify":
        require(not args.confirm_credit_only and not args.qualification and not args.qualification_sha256,
                "OFFLINE_ONLY")
        args.output.mkdir()
        write(args.output / "plan.json", plan)
        report = qualify(rt, parent, sb, plan, suites, ids, args.output)
    else:
        require(args.confirm_credit_only and args.qualification and args.qualification_sha256,
                "LIVE_ADMISSION_REQUIRED")
        require(rt["file_hash"](args.qualification) == args.qualification_sha256, "QUALIFICATION_HASH")
        with ZipFile(args.qualification) as z:
            require(z.testzip() is None, "QUALIFICATION_CRC")
            entries = {n.replace(chr(92), "/").split("/", 1)[1]: n for n in z.namelist()}
            raw = z.read(entries["plan.json"])
            q = json.loads(z.read(entries["report.json"]))
            require(json.loads(raw) == plan and q["valid"] is True and len(q["checks"]) == 9
                    and all(q["checks"].values()) and q["live_model_calls"] == 0
                    and q["plan_sha256"] == sha256(raw).hexdigest(), "QUALIFICATION_INVALID")
        Campaign, _ = controller(rt, parent, sb)
        provider = rt["SubQ"](os.environ.get("SUBQ_API_KEY", ""))
        require(provider.discover()["status"] == "available", "MODEL_NOT_LISTED")
        write(marker, {"output": str(args.output), "qualification_sha256": args.qualification_sha256,
                       "structured_prefix_tree": PREFIX_TREE})
        args.output.mkdir()
        write(args.output / "plan.json", plan)
        summary = Campaign(plan, ids, args.output, provider.complete).run(suites)
        report = {"valid": summary["complete"], "schedule_exhausted": summary["recorded"] == 4,
                  "summary": summary, "original_ordinals": list(range(9, 13))}
    write(args.output / "report.json", report)
    print(rt["canonical"](report))
    return 0 if report["valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
