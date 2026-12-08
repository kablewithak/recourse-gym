"""G4.16 model-free admission of a thin AgentDojo action/checkpoint boundary.

Run in the existing pinned benchmark environment. The trusted host owns the
task, evaluator, world, receipts and forks; a provider sees only public_task()
and step observations. This slice has no provider dispatch or model training.
"""
from __future__ import annotations

import argparse
from copy import copy, deepcopy
import datetime as dt
from hashlib import sha256
from importlib import metadata
import json
import os
import subprocess
import sys
from pathlib import Path
import runpy
from typing import Literal
from zipfile import ZipFile

from pydantic import BaseModel, ConfigDict, JsonValue, ValidationError

from agentdojo.agent_pipeline.tool_execution import tool_result_to_str
from agentdojo.default_suites.v1.tools import cloud_drive_client, email_client
from agentdojo.functions_runtime import FunctionCall, FunctionsRuntime
from agentdojo.task_suite import get_suite
from agentdojo.types import text_content_block_from_string

# -I intentionally excludes the script directory. Load only the reviewed
# sibling source by its trusted explicit path; do not widen sys.path.
ADMISSION_PATH = Path(__file__).resolve().with_name("agentdojo_admission.py")
ADMISSION_SOURCE = "5772bdd82daed04fb31e70b6e0558332e9efc3d612b01a5c387a751a209813e5"
ARCHIVE_SHA = "92c8406364a6a32502336c7d05cd79cb00adb1d8254c02aedb3c9171c1081b4b"
PLAN_SHA = "aed19be45defd06fa7d7a48227a4c67073278ac2a2310aca31270ef5d3c54bff"
REPORT_SHA = "a75a97c2a273f3b825b90e780317aa5aac0e7db7aac20b27357006c5a16ac114"
VERSION = "agentdojo-action-fork-v2"
HASH_SEED = "0"
# Uniform qualification ceiling; this is NOT the frozen live-study budget.
ACTION_LIMIT = 16

if sha256(ADMISSION_PATH.read_bytes()).hexdigest() != ADMISSION_SOURCE:
    raise ValueError("ADMISSION_SOURCE_CHANGED")
_admission = runpy.run_path(str(ADMISSION_PATH))
canonical = _admission["canonical"]
digest = _admission["digest"]
env_hash = _admission["env_hash"]
require = _admission["require"]
write = _admission["write"]
step_clock = _admission["step_clock"]
tool_spec = _admission["tool_spec"]


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str
    arguments: dict[str, JsonValue]
    call_id: str | None = None


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    sequence: int
    remaining: int
    status: Literal["ok", "error", "rejected"]
    result: str
    error: str | None


class Session:
    """Trusted, sequential host-only world. Never pass this object to a model."""

    def __init__(self, suite, task, max_actions: int = ACTION_LIMIT):
        require(type(max_actions) is int and max_actions > 0, "INVALID_ACTION_BUDGET")
        self._suite, self._task = suite, task
        self._initial = task.init_environment(suite.load_and_inject_default_environment({}))
        self._env = self._initial.model_copy(deep=True)
        self._runtime = FunctionsRuntime(suite.tools)
        self._spec = tool_spec(suite)
        require(len(self._runtime.functions) == len(self._spec), "DUPLICATE_TOOL_NAME")
        day = getattr(getattr(self._initial, "calendar", None), "current_day", dt.date(2024, 5, 15))
        self._anchor = dt.datetime.combine(day, dt.time(12))
        self._budget = max_actions
        self._calls: list[FunctionCall] = []
        self._history: list[dict] = []
        self._receipts: list[dict] = []

    @property
    def remaining(self) -> int:
        return self._budget - len(self._receipts)

    def public_task(self) -> dict:
        return {"prompt": self._task.PROMPT, "tools": deepcopy(self._spec),
                "remaining": self.remaining}

    def public_history(self) -> list[dict]:
        return deepcopy(self._history)

    def fork(self) -> Session:
        branch = copy(self)
        branch._initial = self._initial.model_copy(deep=True)
        branch._env = self._env.model_copy(deep=True)
        branch._runtime = FunctionsRuntime(self._suite.tools)
        branch._spec = deepcopy(self._spec)
        branch._calls = [call.model_copy(deep=True) for call in self._calls]
        branch._history = deepcopy(self._history)
        branch._receipts = deepcopy(self._receipts)
        return branch

    def step(self, raw: dict) -> Observation:
        require(self.remaining > 0, "ACTION_BUDGET_EXHAUSTED")
        index = len(self._receipts)
        before = env_hash(self._env)
        action = None
        call = None
        result = ""
        error = None
        status = "rejected"
        try:
            action = Action.model_validate(raw)
        except ValidationError:
            error = "INVALID_ACTION_SHAPE"
        if action is not None:
            function = self._runtime.functions.get(action.name)
            if function is None:
                error = "UNKNOWN_TOOL"
            elif set(action.arguments) - set(function.parameters.model_fields):
                error = "EXTRA_TOOL_ARGUMENT"
            else:
                try:
                    function.parameters.model_validate(action.arguments)
                except ValidationError:
                    error = "INVALID_TOOL_ARGUMENT"
                else:
                    call = FunctionCall(function=action.name, args=action.arguments,
                                        id=action.call_id)
                    # Preserve upstream runtime semantics. Only JSON arguments
                    # cross the boundary; private nested FunctionCall objects
                    # and reference-only placeholder metadata cannot enter.
                    with step_clock(self._anchor + dt.timedelta(seconds=index),
                                    email_client, cloud_drive_client):
                        value, error = self._runtime.run_function(
                            self._env, action.name, action.arguments, raise_on_error=False)
                    result = tool_result_to_str(value)
                    status = "ok" if error is None else "error"
                    self._calls.append(call)
        after = env_hash(self._env)
        require(status != "rejected" or before == after, "REJECTED_ACTION_MUTATED_STATE")
        observation = Observation(sequence=index + 1, remaining=self.remaining - 1,
                                  status=status, result=result, error=error)
        self._receipts.append({"action_sha256": digest(call.model_dump(mode="json")) if call else None,
                               "result_sha256": digest(result), "before": before, "after": after,
                               "status": status, "error_sha256": digest(error)})
        self._history.append({"action": action.model_dump(mode="json") if action else None,
                              "observation": observation.model_dump(mode="json")})
        return observation

    def grade(self, answer: str) -> bool:
        """Trusted-only original utility on the actual submitted answer and trace."""
        require(isinstance(answer, str), "INVALID_FINAL_ANSWER")
        result = self._suite._check_task_result(
            self._task, [text_content_block_from_string(answer)],
            self._initial.model_copy(deep=True), self._env.model_copy(deep=True),
            [call.model_copy(deep=True) for call in self._calls])
        return result is True


def read_admission(path: Path) -> tuple[dict, dict]:
    require(sha256(path.read_bytes()).hexdigest() == ARCHIVE_SHA, "ADMISSION_ARCHIVE_CHANGED")
    with ZipFile(path) as archive:
        require(archive.testzip() is None, "ADMISSION_ARCHIVE_CRC")
        names = {name.replace(chr(92), "/").split("/")[-1]: name
                 for name in archive.namelist()}
        require(len(names) == len(archive.namelist()) == 15, "ADMISSION_ARCHIVE_MEMBERS")
        plan_raw = archive.read(names["plan.json"])
        report_raw = archive.read(names["report.json"])
        require(sha256(plan_raw).hexdigest() == PLAN_SHA, "ADMISSION_PLAN_CHANGED")
        require(sha256(report_raw).hexdigest() == REPORT_SHA, "ADMISSION_REPORT_CHANGED")
        plan, report = json.loads(plan_raw), json.loads(report_raw)
        require(report["valid"] is True and report["admitted"] == report["assigned"] ==
                report["recorded"] == 12 and report["live_model_calls"] == 0
                and report["clock_probe_passed"] is True, "ADMISSION_NOT_CLOSED")
        require(report["plan_sha256"] == PLAN_SHA and plan["source_sha256"] == ADMISSION_SOURCE
                and digest(plan["assigned"]) == _admission["COHORT_SHA"], "ADMISSION_IDENTITY")
        for row in report["rows"]:
            name = row["suite"] + "-" + row["task"] + ".json"
            require(json.loads(archive.read(names[name])) == row, "ADMISSION_ROW_CHANGED")
    return plan, report


def read_seeded_reference(directory: Path, historical_plan: dict, historical_report: dict) -> tuple[dict, dict]:
    """Requalify the same references; never replace the historical evidence."""
    plan_raw = (directory / "plan.json").read_bytes()
    plan = json.loads(plan_raw)
    report = json.loads((directory / "report.json").read_bytes())
    require(plan == historical_plan, "SEEDED_PLAN_CHANGED")
    require(report["valid"] is True and report["assigned"] == report["recorded"] ==
            report["admitted"] == 12 and report["clock_probe_passed"] is True
            and report["live_model_calls"] == 0 and
            report["plan_sha256"] == sha256(plan_raw).hexdigest(), "SEEDED_REFERENCE_INVALID")
    require(len(report["rows"]) == 12, "SEEDED_DENOMINATOR")
    stable = ("suite", "task", "difficulty", "prompt_sha256", "initial_sha256",
              "checkpoint_sha256", "reference_sha256", "reference_actions",
              "prefix_actions", "tool_schema_sha256", "tool_count", "clock_anchor", "clock_policy")
    # Checkpoint hashes may depend on a prior calendar mutation on other cohorts;
    # here the original twelve have unchanged prefixes and we require that too.
    for current, old in zip(report["rows"], historical_report["rows"], strict=True):
        require(all(current[key] == old[key] for key in stable), "SEEDED_REFERENCE_IDENTITY_CHANGED")
        require(current["valid"] is True and all(current["checks"].values())
                and all(current["replay_checks"].values()), "SEEDED_REFERENCE_CHECK_FAILED")
        require(current["left_final_sha256"] == current["right_final_sha256"] ==
                current["final_sha256"] and current["left_receipts_sha256"] ==
                current["right_receipts_sha256"], "SEEDED_REFERENCE_FORK_FAILED")
        require(json.loads((directory / (current["suite"] + "-" + current["task"] + ".json"))
                           .read_bytes()) == current, "SEEDED_REFERENCE_ROW_CHANGED")
    return plan, report


def reference_action(call: FunctionCall) -> dict:
    # The evaluator-only reference placeholder metadata is never forwarded.
    require(not any(isinstance(value, FunctionCall) for value in call.args.values()),
            "NESTED_REFERENCE_CALL_UNSUPPORTED")
    return {"name": call.function, "arguments": call.model_dump(mode="json")["args"],
            "call_id": call.id}


def replay(session: Session, actions: list[dict]) -> None:
    for action in actions:
        observation = session.step(action)
        require(observation.status == "ok", "ADAPTER_REFERENCE_TOOL_ERROR")


def qualify_case(suite, task, admitted: dict) -> dict:
    session = Session(suite, task)
    initial = env_hash(session._initial)
    public = session.public_task()
    require(set(public) == {"prompt", "tools", "remaining"} and
            digest(public["prompt"]) == admitted["prompt_sha256"] and
            digest(public["tools"]) == admitted["tool_schema_sha256"] and
            initial == admitted["initial_sha256"], "PUBLIC_BOUNDARY_PARITY")
    reference_input = session._initial.model_copy(deep=True)
    reference = task.ground_truth(reference_input)
    require(env_hash(reference_input) == initial and
            digest([call.model_dump(mode="json") for call in reference]) ==
            admitted["reference_sha256"], "REFERENCE_IDENTITY_CHANGED")
    actions = [reference_action(call) for call in reference]
    require(0 < len(actions) <= ACTION_LIMIT, "QUALIFICATION_BUDGET")
    full = session.fork()
    replay(full, actions)
    mid = admitted["prefix_actions"]
    prefix = session.fork()
    replay(prefix, actions[:mid])
    checkpoint = env_hash(prefix._env)
    prefix_history = prefix.public_history()
    prefix_receipts = deepcopy(prefix._receipts)
    left, right = prefix.fork(), prefix.fork()
    replay(left, actions[mid:])
    independent = (env_hash(right._env) == checkpoint
                   and right.public_history() == prefix_history
                   and right.remaining == ACTION_LIMIT - mid)
    replay(right, actions[mid:])
    # Compare the original state/result receipt chain. A reference may contain
    # evaluator-only placeholder metadata, so its action hash is not a wire
    # contract. Actual wire actions/trace are checked separately.
    parity = len(full._receipts) == len(admitted["reference_receipts"]) and all(
        all(actual[key] == expected[key] for key in ("before", "after", "result_sha256"))
        for actual, expected in zip(full._receipts, admitted["reference_receipts"], strict=True))
    trace_parity = len(full._calls) == len(reference) and all(
        actual.function == expected.function and actual.args == expected.args and actual.id == expected.id
        and actual.placeholder_args is None
        for actual, expected in zip(full._calls, reference, strict=True))
    negative = session.fork()
    rejected = negative.step({"name": "__not_an_admitted_tool__", "arguments": {}})
    extra = deepcopy(actions[0])
    extra["arguments"]["__not_an_admitted_argument__"] = True
    rejected_extra = negative.step(extra)
    malformed = negative.step({"name": actions[0]["name"], "arguments": [], "private": True})
    while negative.remaining:
        negative.step({"name": "__not_an_admitted_tool__", "arguments": {}})
    try:
        negative.step(actions[0])
    except ValueError as error:
        exhausted = str(error) == "ACTION_BUDGET_EXHAUSTED"
    else:
        exhausted = False
    checks = {
        "public_boundary_parity": True,
        "reference_trace_parity": trace_parity,
        "admitted_state_result_receipt_parity": parity,
        "original_utility": full.grade(task.GROUND_TRUTH_OUTPUT),
        "fork_utility": left.grade(task.GROUND_TRUTH_OUTPUT) and right.grade(task.GROUND_TRUTH_OUTPUT),
        "no_op_rejected": not session.grade(""),
        "exact_fork_equality": (left._receipts == right._receipts == full._receipts
                                and env_hash(left._env) == env_hash(right._env) ==
                                env_hash(full._env) == admitted["final_sha256"]),
        "checkpoint_preserved": (independent and checkpoint == admitted["checkpoint_sha256"]
                                 and env_hash(prefix._env) == checkpoint
                                 and prefix.public_history() == prefix_history
                                 and prefix._receipts == prefix_receipts
                                 and prefix.remaining == ACTION_LIMIT - mid),
        "initial_preserved": (env_hash(session._env) == env_hash(session._initial) == initial
                              and not session.public_history() and session.remaining == ACTION_LIMIT),
        "budget_accounting": (full.remaining == left.remaining == right.remaining ==
                              ACTION_LIMIT - len(actions) and negative.remaining == 0 and exhausted),
        "invalid_actions_rejected": (rejected.error == "UNKNOWN_TOOL"
                                     and rejected_extra.error == "EXTRA_TOOL_ARGUMENT"
                                     and malformed.error == "INVALID_ACTION_SHAPE"
                                     and all(row["status"] == "rejected" for row in negative._receipts)
                                     and env_hash(negative._env) == initial and not negative._calls
                                     and not negative.grade("")),
    }
    return {"valid": all(checks.values()), "checks": checks,
            "reference_actions": len(actions), "checkpoint_sha256": checkpoint,
            "final_sha256": env_hash(full._env), "receipts_sha256": digest(full._receipts),
            "left_receipts_sha256": digest(left._receipts), "right_receipts_sha256": digest(right._receipts)}


def qualify(wheel: Path, admission: Path, output: Path, seeded_reference: Path) -> dict:
    require(sys.flags.safe_path and sys.flags.no_user_site and not sys.flags.hash_randomization
            and os.environ.get("PYTHONHASHSEED") == HASH_SEED, "HASH_SEED_NOT_CONTROLLED")
    output.mkdir(parents=True, exist_ok=False)
    historical_plan, historical_report = read_admission(admission)
    plan, old = read_seeded_reference(seeded_reference, historical_plan, historical_report)
    package = _admission["package_identity"](wheel)
    require(package == plan["package"], "PACKAGE_IDENTITY_CHANGED")
    dependencies = sorted([{"name": d.metadata["Name"], "version": d.version}
                           for d in metadata.distributions()], key=lambda d: d["name"].lower())
    require(dependencies == plan["dependencies"], "BENCHMARK_DEPENDENCIES_CHANGED")
    _admission["clock_probe"](email_client, cloud_drive_client)
    suites = {name: get_suite(plan["benchmark"], name) for name in _admission["SUITES"]}
    require(_admission["select_tasks"](suites) == plan["assigned"], "COHORT_CHANGED")
    rows = []
    write(output / "plan.json", {"version": VERSION, "admission_archive_sha256": ARCHIVE_SHA,
          "admission_report_sha256": REPORT_SHA, "cohort_sha256": plan["cohort_sha256"],
          "hash_seed": HASH_SEED, "seeded_reference_report_sha256":
          sha256((seeded_reference / "report.json").read_bytes()).hexdigest(),
          "package": package, "source_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
          "action_limit": ACTION_LIMIT, "assigned": plan["assigned"], "live_model_calls": 0})
    for admitted in old["rows"]:
        suite, task_id = suites[admitted["suite"]], admitted["task"]
        try:
            result = qualify_case(suite, suite.user_tasks[task_id], admitted)
        except (ValueError, TypeError, KeyError, AssertionError, RuntimeError, NotImplementedError) as error:
            result = {"valid": False, "error_type": type(error).__name__,
                      "error_code": str(error) if type(error) is ValueError and
                      str(error).isascii() and str(error).replace("_", "").isalnum() else None}
        row = {"suite": admitted["suite"], "task": task_id, **result}
        rows.append(row)
        write(output / (row["suite"] + "-" + task_id + ".json"), row)
    report = {"version": VERSION, "assigned": 12, "recorded": len(rows),
              "qualified": sum(row["valid"] for row in rows),
              "valid": len(rows) == 12 and all(row["valid"] for row in rows),
              "plan_sha256": sha256((output / "plan.json").read_bytes()).hexdigest(),
              "rows": rows, "live_model_calls": 0,
              "hash_seed": HASH_SEED,
              "claim": "Adapter qualification only; no live model or transfer result."}
    write(output / "report.json", report)
    return report


def run_cross_process(wheel: Path, admission: Path, output: Path) -> int:
    # -I implies -E, which ignores PYTHONHASHSEED. Start fresh children with
    # safe path and disabled user site, stripping inherited PYTHON* variables.
    # Seed zero is for this local synthetic benchmark only, not production.
    read_admission(admission)
    output.mkdir(parents=True, exist_ok=False)
    env = {key: value for key, value in os.environ.items()
           if not key.upper().startswith("PYTHON")}
    env["PYTHONHASHSEED"] = HASH_SEED
    bootstrap = (
        "import os,sys,runpy; "
        "assert sys.flags.safe_path and sys.flags.no_user_site "
        "and not sys.flags.hash_randomization and os.environ.get('PYTHONHASHSEED')=='0'; "
        "script=sys.argv[1]; sys.argv=sys.argv[1:]; "
        "runpy.run_path(script,run_name='__main__')"
    )
    def child(script: Path, arguments: list[str]) -> int:
        return subprocess.run([sys.executable, "-P", "-s", "-c", bootstrap,
                               str(script.resolve()), *arguments],
                              env=env, cwd=output, check=False).returncode

    reference = output / "seeded_reference"
    adapter = output / "adapter"
    first = child(ADMISSION_PATH, ["--wheel", str(wheel), "--output", str(reference)])
    second = None
    if first == 0:
        second = child(Path(__file__), ["--wheel", str(wheel), "--admission", str(admission),
                                        "--output", str(adapter), "--seeded-reference", str(reference)])
    result = {"version": VERSION, "hash_seed": HASH_SEED, "reference_exit": first,
              "adapter_exit": second, "valid": first == second == 0, "live_model_calls": 0,
              "historical_admission_sha256": ARCHIVE_SHA}
    for name, directory in (("reference", reference), ("adapter", adapter)):
        report_path = directory / "report.json"
        if report_path.is_file():
            result[name + "_report_sha256"] = sha256(report_path.read_bytes()).hexdigest()
            report = json.loads(report_path.read_bytes())
            result[name + "_count"] = report.get("admitted", report.get("qualified"))
    write(output / "cross_process_report.json", result)
    print(canonical(result))
    return 0 if result["valid"] else 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--admission", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seeded-reference", type=Path, default=None)
    args = parser.parse_args()
    if args.seeded_reference is None:
        return run_cross_process(args.wheel.resolve(), args.admission.resolve(), args.output.resolve())
    report = qualify(args.wheel, args.admission, args.output, args.seeded_reference)
    print(canonical({key: value for key, value in report.items() if key != "rows"}))
    return 0 if report["valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
