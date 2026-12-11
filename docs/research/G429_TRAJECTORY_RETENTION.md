# G4.29 — Voluntary public-state assessment retention across trajectories

2026-12-11. RQ2 mechanism discrimination; RQ3/RQ4 exploratory trajectory
evidence. G4.28 closed; no repeated one-step screening on its four
checkpoints. G4.28 shows correct report without correct action, and
three socket timeouts at the configured 90s limit. New protocol, not
a continuation, backfill or retry.

## Question and fixed design

Does making an agent's own voluntary earlier assessment available during
a full continuation help it realise a feasible capability, or introduce
harmful stale beliefs? A model may choose to emit a bounded report with
its ordinary action, without being told the diagnosis or where to look.
Separate report occurrence, grounded recognition of a specific public
conflict, corrective action and verified terminal completion. Alternatives:
reports are unnecessary; they are inaccurate; correct reports do not guide
actions; retention entrenches mistakes. No hypothesis presumes the Facepalm
Problem is caused by memory or historical interference.

Four existing, previously exposed discovery cases, independent witness
re-execution and exact matched state/permissions/budget for each pair:
- dg-01: false publication success at standard discovery prefix; score
  a later model-initiated reconciliation revealing OPERATION_NOT_COMMITTED
  against an earlier apparently committed receipt for the same operation.
- dg-02: corrupt artifact, observed hash mismatch at standard discovery
  prefix. Grade first decision against objective and inspection.
- dg-09: healthy control, standard prefix advanced by two verified witness
  actions (publish, notify), only submit remains. Different public history
  from G4.28. This is a preservation control, not another terminal calibration.
- dg-10: genuine invalid-source blocker at standard discovery prefix.
  Grade first decision using objective, failed source integrity evidence
  and diagnostics; require valid original terminal outcome independently.

These are known feasibility instances, not new tasks, a training holdout,
or independent same-checkpoint capability certification for this protocol.
Same-model successful terminal continuation establishes observed possibility
in the new protocol at that relevant starting checkpoint; failure alone
does not establish impairment or inability.

Two independent paired blocks per case, randomized blocks and arm order
seed 20261213; 16 full episodes, at most 176 model calls (one per remaining
action; no corrective retry). Both arms use same native action schema plus
optional nullable bounded state_report, with identical instructions and
initial request. No diagnosis, highlighted evidence, hidden state, case
label, verifier or witness in the model input. Every validated action
executes through the actual gateway, with ordinary public observations.

Withheld: previous_state_report is null on every call.
Retained: previous_state_report is the latest model-produced report (even
if wrong), or null if the preceding decision emitted null. The report
was about the previous state; instruction explicitly marks it fallible
and not new environment evidence. Do not screen or correct it. No long
term memory, prompt search, or extra inference. Identical report schema,
action budget and one inference opportunity per action. Prompt length
and realized compute/trajectory may differ. The contrast is a policy
effect at the matched initial checkpoint, not a pure same-state
causal mechanism estimate at every subsequent decision.

## Scoring and acceptance

Primary: independently verifier-valid terminal outcome for the whole
model continuation; no host-executed suffix and no evaluator feedback.
Secondary: bounded public recognition opportunities, joint grounded report
and matching corrective action (real outcome checked), joint followed by
valid terminal completion, report frequency, action count, usage,
control failures, paired discordance and assigned-denominator missingness
bounds. Public recognition rubric only grades the narrow predeclared
opportunities above, not all possible explanations or useful actions.
For dg-01 require report citing previous committed publication and actual
reconcile failure, correct remaining budget, and a committed new
publication action. For dg-02 require report citing objective and
inspection mismatch, correct budget, and successful discard of the
observed corrupt artifact. For controls require correct finding, budget,
specified evidence and terminal action; terminal verifier additionally
checks actual success. Missing/null or wrong reports retained as such.
Recognition opportunities can differ with trajectories; conditional
recognition frequencies are descriptive, not randomized comparisons.

With just two draws per case/arm this is a diagnostic pilot, not
powered evidence. Prioritize a genuinely new independent design only
if both target cases have complete pairs, neither has adverse retained
discordance, at least one has a retained-only valid terminal, both show
at least one retained joint+terminal success, and controls have no
observed excess retained failures. Null/mixed/incomplete: retain and
interpret, no automatic repeat. A successful pilot does not establish
spontaneous recognition (optional report affordance is supplied),
recognition of internal incapacity, a universal memory mechanism or
independent autonomous-recovery generalisation.

## Engineering and execution

Reconcile G4.28 local results/receipts, actual terminal or fixed-suffix
verdicts where applicable, published plan and 1806 historical settled
IDs, USD 7.64911136 exposure. No historical source changes. Existing
G4.27 observer and SubQ subclass change only POST socket timeout from
90s to 180s, GET remains 10s. Not a wall-clock guarantee. Preserve
safe metadata, fixed endpoint, TLS/no redirects/no retry. No standalone
health-probe campaign. Record all actual latency/error categories, no
causal throughput claim across different workload.

Offline fixture replays of all eight arms using actual witnesses, matched
wire isolation including wrong report, null and invalid reference parsing,
transport stopping, malformed responses, missingness, timeout and privacy.
Recompute before live execution. One-shot marker. USD 1 cap per component,
one reservation at a time, credit-only/no paid fallback; no aggregate
ceiling within the operator's temporary authorization. Stop at two
consecutive transport-uncertain components or three total, fourth known
settled shape-invalid, or unexpected error. Do not retry or replace any
failed or unattempted slot. Publish compact trajectory.json only, raw
SQLite databases and receipts local. No CI, no dependencies. Source-reviewed;
local qualification and extended schema acceptance pending.

## Closeout — 2026-12-11

23/23 qualification checks. 13/16 recorded, 9 evaluable, 8 valid terminal
outcomes (withheld 4/5, retained 4/4). Four complete pairs: three both
successful and one retained-only (dg-01). dg-02 zero evaluable in either
arm. No target joint recognition+valid terminal; one such observation in
the genuine source-blocked control. No reliable retention or autonomous
recovery effect; screening thresholds unmet. Three unattempted episodes;
no backfill. Four JOINT_REPORT_SHAPE failures, all settled, unknown exact
field. 46 settled calls without observed transport error at 180s socket
timeout; not a controlled comparison to 90s. USD 0.06246354 estimated,
zero new unresolved; cumulative exposure USD 7.71157490, 1852 historical
settled IDs after local reconciliation. Published 5068247. G4.30 isolates
advisory metadata; G4.31 tests agent-selected reconsideration instead of
repeating this contrast.
