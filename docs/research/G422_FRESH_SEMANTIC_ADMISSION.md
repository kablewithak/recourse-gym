# G4.22 — fresh external semantic capability admission

Status: offline implementation committed at 36a11520af04c898b217755ecd95821f78e204e7.
CLOSED: local qualification passed; no live calls occurred.

## Research decision

G4.19/20 elicited assessments and G4.21 attribution remain narrow and
exploratory. Do not repeat or optimize those exposed cases. The target
is the same-model demonstrated/realised capability gap, followed by
recognition before external diagnosis and verified self-directed recovery.
Ordinary sampling, missing knowledge, infeasibility and boundary errors
must be separated. The earlier external pilot demonstrated competence
(6/6 evaluable structured successes) but zero trigger opportunities.
Do not recycle that pilot's repeated-action trigger or rerun its tasks.

Literature overlap checked 2026-12-09 at abstract/indexed-summary level:
- Self-Correction Bench (https://arxiv.org/abs/2507.02778) and
  The Self-Correction Illusion (https://arxiv.org/abs/2606.05976):
  self/external attribution and role framing already investigated.
- ReflecTool-Bench (https://aclanthology.org/2026.findings-acl.86/):
  tool-use critique and unprompted self-reflection already evaluated.
- Causal Agent Replay (https://arxiv.org/abs/2606.08275),
  ReplayRCA (https://arxiv.org/abs/2610.41025), and When Harnesses
  Lose the Signal (https://arxiv.org/abs/2610.00372):
  executable counterfactual replay and recovery intervention overlap.
- Agentic Self-Awareness (https://arxiv.org/abs/2610.19226):
  feasibility judgment, warranted action and reconsideration alignment.
- When to Intervene? (https://arxiv.org/abs/2610.36471):
  natural errors and local self-recovery prediction.
- Attributing Agent Failures to Their History Needs an Executed
  Counterfactual (https://arxiv.org/abs/2611.05650): replay reporting
  and equivalence concerns.

Primary HTML for several recent preprints was inaccessible in this pass.
These are overlap warnings, not a full-method comparison or novelty claim.
A defensible candidate contribution is the conditional same-model gap
at an independently verified actual checkpoint, with explicit
recognition measured before repair and compared to equal-opportunity
ordinary redecision, including harm and nonrecognition. Not established
as novel. No publication claim until method-level comparison.

## Offline selection and admission

Reuse the installed AgentDojo 0.1.35/v1.2.2 and existing qualified
Session/utility/clock/structured boundary. No dependency, new simulator,
or new synthetic scenarios. Two new task IDs only, one each from workspace
and slack. Exclude all twelve historical admission IDs. From untouched
HARD tasks, prefilter reference structure: 3–8 calls, >=2 distinct tools,
reference generation preserves initial state, normalizable tool actions.
Count structural exclusions and generation-invalid candidates; do not
run witnesses until fixed selection. Hash-sort with seed
g422-semantic-capability-20261209; select first per suite. No favorable
replacement after qualification. Do not treat public benchmark tasks as
private training holdouts. Reference metadata stays evaluator-side.

Validate original seeded archive, installed wheel, dependencies, tool
schemas and clock. Execute original upstream reference and grade, replay
through the existing adapter, require exact fork/receipt parity and
negative no-op/invalid-action checks. Require state actually changes and
even the reference answer alone at genesis fails original utility.
This selects tool-dependent, stateful tasks; difficulty labels are not
model failure evidence. Two separate deterministic-seed processes must
produce byte-identical compact reports. Record missing/invalid admissions,
do not silently replace. No reference actions, answer, raw environment or
tool result text in the published report.

Only after reviewing admission may a fresh live protocol be frozen.
Candidate: observe full natural model acquisitions without injecting a
failure or waiting for a repeat selector. Preserve successful controls
and all invalidity. A real failed decision needs an independently
verified attainable outcome from the same predecision state and observed
same-model valid continuation; do not infer capability from a reference
witness. Before revealing diagnosis/feedback, test model-authored
recognition and compare recovery against an equal-call generic
redecision and unchanged fresh draws. No external cue in the intrinsic
recognition arm. Freeze eligibility, denominator, controls, budgets and
grounding rubric before dispatch. If no natural eligible failures, report
no estimate, not a zero effect or manufactured trigger. A local correction
is not full-task recovery. Do not turn this into another benchmark
integration cycle; stop on admission failure, no new task bank.

Current exposure USD 5.00441380 under existing USD 10 ceiling.
This gate incurs zero inference cost; live budget not yet assigned.
New live admission requires historical raw receipt reconciliation
through G4.21 and frozen matched protocol. No paid fallback.

Run with the already qualified dedicated benchmark interpreter
Python 3.12.10, not the main venv. The runner launches two children
with -P -s and PYTHONHASHSEED=0 (not -I, which ignores PYTHONHASHSEED).
Publish only docs/research/evidence/g422/admission.json.


## Closeout — 2026-12-09

Published [admission](evidence/g422/admission.json) at
419f92e98844e57310fbb5d3ca9a4c1325afe602. Selected workspace/user_task_21
and slack/user_task_4. Both HARD, three reference calls each, 13/13
checks per task, cross-process report bytes equal. Worker SHA-256
da010aa8c18748c429443de56d11dc2466cb33471f55ca2be1112132f699fa1e.
Cohort SHA-256
271c2d9bceea5ccee4af0c4a4fc2dc4d5eaff7924fe5710ce447a677ab26cc26.
All twelve earlier IDs excluded. Eight untouched HARD candidates,
seven structurally eligible, no reference generation errors.
Both state-changing references verified; even ground-truth answer
without tool actions fails utility. Zero inference. The compact report
was reviewed remotely; worker bytes not independently accessed remotely.
Qualification is feasibility, not model capability.

Advance to G4.23 [natural acquisition](G423_NATURAL_ACQUISITION.md).
No further benchmark admission or task replacement.
