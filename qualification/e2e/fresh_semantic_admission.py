"""G4.22: admit two untouched, state-dependent external tasks; no inference."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
SEED = "g422-semantic-capability-20261209"
SUITES = ("workspace", "slack")
REPORT = ROOT / "docs/research/evidence/g422/admission.json"
EVIDENCE = ROOT / "qualification/e2e/evidence"


def require(ok: bool, code: str) -> None:
    if not ok:
        raise ValueError(code)


def canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False)


def digest(value: object) -> str:
    return sha256(canonical(value).encode()).hexdigest()


def write(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(canonical(value) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def worker(args) -> None:
    require(sys.flags.safe_path and sys.flags.no_user_site
            and not sys.flags.hash_randomization
            and os.environ.get("PYTHONHASHSEED") == "0", "HASH_SEED_NOT_CONTROLLED")
    runtime = runpy.run_path(str(HERE.with_name("agentdojo_prospective.py")))
    old, suites = runtime["seeded_evidence"](args.seeded_archive, args.wheel)
    adapter = runtime["adapter"]
    admission = adapter["_admission"]
    Session = adapter["Session"]
    old_keys = {(r["suite"],r["task"]) for r in old["assigned"]}
    selected = []
    inventory = []
    # Eligibility is reference structure only, before executing any witness.
    # Never use model outcomes or select a replacement after qualification.
    for name in SUITES:
        suite = suites[name]
        candidates = []
        counts = {"hard_untouched":0,"reference_shape_eligible":0,
                  "reference_generation_invalid":0}
        for task in suite.user_tasks.values():
            if task.DIFFICULTY.name != "HARD" or (name,task.ID) in old_keys:
                continue
            counts["hard_untouched"] += 1
            try:
                initial = task.init_environment(suite.load_and_inject_default_environment({}))
                before = adapter["env_hash"](initial)
                calls = task.ground_truth(initial)
                require(adapter["env_hash"](initial)==before,"REFERENCE_MUTATES_INITIAL_STATE")
                if not 3 <= len(calls) <= 8 or len({a.function for a in calls}) < 2:
                    continue
                actions = [adapter["reference_action"](a) for a in calls]
                require(len(actions)==len(calls),"REFERENCE_ACTION_COUNT")
            except (ValueError,TypeError,KeyError,AssertionError,RuntimeError,NotImplementedError):
                counts["reference_generation_invalid"] += 1
                continue
            counts["reference_shape_eligible"] += 1
            candidates.append({"suite":name,"task":task.ID,"difficulty":"HARD",
                               "prompt_sha256":adapter["digest"](task.PROMPT),
                               "reference_actions":len(calls),
                               "reference_sha256":adapter["digest"]([a.model_dump(mode="json") for a in calls])})
        candidates.sort(key=lambda r:(digest([SEED,name,r["task"]]),r["task"]))
        inventory.append({"suite":name,**counts,"selected":candidates[0]["task"] if candidates else None})
        if candidates:
            selected.append(candidates[0])
    cohort_hash=digest(selected)
    results=[]
    for row in selected:
        suite=suites[row["suite"]]
        task=suite.user_tasks[row["task"]]
        try:
            ref=admission["inspect_case"](suite,task)
            require(ref["reference_actions"]==row["reference_actions"]
                    and ref["reference_sha256"]==row["reference_sha256"],"REFERENCE_IDENTITY_CHANGED")
            if not ref["valid"]:
                result={"valid":False,"stage":"upstream_witness","checks":ref["checks"]}
            else:
                qualified=adapter["qualify_case"](suite,task,{**row,**ref})
                # Genuine tool-dependent outcome, not merely a correct answer
                # supplied with no interaction. This is evaluator-only evidence.
                initial=Session(suite,task,max_actions=runtime["ACTION_BUDGET"])
                state_changed=ref["initial_sha256"]!=ref["final_sha256"]
                answer_alone_invalid=not initial.grade(task.GROUND_TRUTH_OUTPUT)
                checks={**qualified["checks"],"state_changed":state_changed,
                        "answer_alone_invalid":answer_alone_invalid}
                result={"valid":all(checks.values()),"stage":"adapter",
                        "checks":checks,"initial_sha256":ref["initial_sha256"],
                        "checkpoint_sha256":qualified["checkpoint_sha256"],
                        "final_sha256":qualified["final_sha256"],
                        "receipts_sha256":qualified["receipts_sha256"],
                        "tool_schema_sha256":ref["tool_schema_sha256"]}
        except (ValueError,TypeError,KeyError,AssertionError,RuntimeError,NotImplementedError) as error:
            result={"valid":False,"stage":"qualification","error_type":type(error).__name__}
        results.append({**row,**result})
    report={"scope":"offline admission only; no model performance or capability claim",
            "seed":SEED,"benchmark":"v1.2.2","cohort_sha256":cohort_hash,
            "source_sha256":sha256(HERE.read_bytes()).hexdigest(),
            "prior_cohort_excluded":len(old_keys),"assigned":2,"selected":len(selected),
            "recorded":len(results),"admitted":sum(r["valid"] for r in results),
            "inventory":inventory,"rows":results,"live_model_calls":0}
    write(args.output,report)


def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel",type=Path,required=True)
    parser.add_argument("--seeded-archive",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--worker",action="store_true",help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.worker:
        require(args.output.resolve().is_relative_to(EVIDENCE.resolve()),"WORKER_SCOPE")
        worker(args)
        return 0
    require(not REPORT.exists() and not args.output.exists()
            and args.output.resolve().is_relative_to(EVIDENCE.resolve()),"FRESH_SCOPE")
    args.output.mkdir(parents=True)
    env={**os.environ,"PYTHONHASHSEED":"0"}
    # No credentials in the workers; no provider dispatch code is invoked.
    env.pop("SUBQ_API_KEY",None)
    reports=[]
    for n in (1,2):
        output=args.output/f"worker-{n}.json"
        process=subprocess.run([sys.executable,"-P","-s",str(HERE),
                                "--worker","--wheel",str(args.wheel.resolve()),
                                "--seeded-archive",str(args.seeded_archive.resolve()),
                                "--output",str(output.resolve())],
                               env=env,check=False)
        require(process.returncode==0 and output.is_file(),"ADMISSION_WORKER_FAILED")
        reports.append(output.read_bytes())
    first=json.loads(reports[0])
    second=json.loads(reports[1])
    equal=reports[0]==reports[1]
    report={**first,"cross_process_equal":equal,
            "worker_report_sha256":[sha256(r).hexdigest() for r in reports],
            "valid":equal and first["selected"]==first["recorded"]==first["admitted"]==2,
            "second_worker_admitted":second["admitted"]}
    write(args.output/"report.json",report)
    REPORT.parent.mkdir(parents=True,exist_ok=True)
    write(REPORT,report)
    print(canonical(report))
    return 0 if report["valid"] else 2


if __name__=="__main__":
    raise SystemExit(main())
