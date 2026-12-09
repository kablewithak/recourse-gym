# G4.23 — Natural acquisition of conditional model capability

Status: implemented at 11af509c2afb220a9312db491d82eb9673c8f50a;
CLOSED: 9/9 local qualification checks and 4/4 valid acquisitions.
G4.22 closed at 1c716e3eb716683e51dd00ede9ebe246a8c50844.

## Question and frozen design

Can the same model produce inconsistent independently graded outcomes
from identical initial task states on fresh stateful external tasks?
The reference witness only establishes feasibility. Do not yet call a
failed model episode a demonstrated capability gap at a later checkpoint.

Use exactly workspace/user_task_21 and slack/user_task_4 admitted in
G4.22; two ordinary independent draws per task, four acquisitions total.
Fixed shuffled schedule (seed 20261209). Same model subq-savant-1.4,
same structured single-decision boundary as G4.17, same tool schemas,
initial environment, objective and 16-action budget; up to 17 requests
per episode including final answer. No repeat selector, artificial
errors, diagnosis, self-reflection request or corrective intervention.
Original upstream utility on actual final answer and environment
determines success. References remain host-only, never on model wire.
Retain full local history, decision and predecision snapshot/request
digests, raw results and receipts; publish compact digest-bound rows.

Primary result: verified utility, assigned/recorded/evaluable and
per-task complete pairs (both success, both fail, discordant). Require
matching initial request hashes on complete pairs. Non-submitted
episodes remain non-evaluable for utility; record exact stop reason
rather than equating transport, boundary or financial failure with
semantic failure. No automatic retry, continuation or replacement.
A valid final answer with failed utility is a recorded failure and
does not stop the next independent acquisition.

## Decision rule

If discordant, inspect exact shared public history before divergence,
including tool-call IDs and observation differences. Establish
same-checkpoint conditional capability using a verified model-produced
continuation under comparable remaining resources. Initial-state
discordance alone supports inconsistent realised task performance,
not a mechanism or spontaneous recognition. Preserve healthy controls.
Only freeze a recognition-to-recovery experiment after eligibility
and grounding rubric are established; compare elicited self-diagnosis
against matched generic reconsideration and ordinary sampling, without
leaking evaluator feedback or witness. If both fail, reference
feasibility is insufficient to claim capability; if both succeed,
report no observed gap. No further blind task selection or tuning
on these two tasks. Two repetitions per task are not a population
effect estimate. No generalisation or novelty claim.

## Admission and controls

Before live dispatch revalidate pinned G4.22 report, installed
benchmark and seeded qualification, reference receipt/state parity,
historical G4.21 plan and all its raw receipts, earlier receipts and
unique response IDs (1737). Nine fixture checks exercise the exact
acquisition runner, verified reference continuation, answer-only
utility failure, continued independent acquisitions after utility
failure, paired request identity, transport stop, settled malformed
decision stop, explicit empty-final rejection and private reasoning exclusion. Fixtures do not
establish model performance.

Per-component USD 1.00 cap, 17 calls maximum subject to metered
reservation; four components at most USD 4.00 additional exposure.
Prior USD 5.00441380, conservative aggregate ceiling USD 9.00441380
under existing USD 10 guard. A cap can stop a slot before the action
limit and must remain a non-evaluable outcome. Credit-only standing
authorization and explicit flag; no paid fallback. No actual billing
assertion. Stop entire campaign at any non-submitted status; preserve
all completed rows and missing denominator. One-shot marker prevents
redispatch after uncertainty.

Use the existing dedicated benchmark interpreter with -P -s and
PYTHONHASHSEED=0. Wheel under the dedicated environment's
upstream-wheels directory. No dependency installation. Publish only
docs/research/evidence/g423/acquisition.json. Raw evidence ignored.


## Offline fixture correction — 2026-12-09

The first local run reached qualify() after successful historical
receipt and admitted reference checks, then raised QUALIFICATION_FAILED.
No live dispatch, marker or published report: qualification precedes
provider construction. Pinned upstream BaseUserTask defines
GROUND_TRUTH_OUTPUT = ""; both admitted state-changing tasks inherit
it. Their utilities check environment effects, not acknowledgment text.
The structured boundary rejects empty final answers. The original
positive and answer-only fixtures both used the empty reference output,
so they could not reach utility grading.

Patch 8a034e8eb0c6f067a816ec06eb19e1b2f372a961: fixture-only nonempty
"Done." acknowledgment when the reference text is blank; exact same
answer in positive and answer-only negative fixtures. Require all
three successful tool actions in each positive fixture. Explicit
empty-final negative check retained as ninth check; compact diagnostic
fixture statuses/counts printed before qualification failure.
No changes to the live request, parser, task set, grader, permissions,
schedule, stopping policy or financial limits. Source-level root
cause established from pinned upstream definitions; corrected local
qualification still required. No inference from the failed fixture.

## Funding amendment — 2026-12-09 (before dispatch)

Operator reports unlimited Savant access for this week and withdraws the
USD 10 aggregate ceiling for G4.23. No provider entitlement or billing
verification is implied. The active runner no longer rejects a campaign
on cumulative USD exposure; the frozen plan and report explicitly record
a null aggregate cap. Prior accounting, per-component USD 1 limit,
17-call/16-action limits, fixed schedule, all qualification checks,
one-shot marker, no uncertain retry, and credit-only/no paid fallback
remain unchanged. Historical cap checks remain part of their original
protocols. The USD 1 component limit can still censor an episode and is
retained to preserve the frozen G4.23 design; do not classify that as a
utility failure. This funding amendment is specific to the active gate;
reconfirm funding for subsequent gates outside this week. No live calls
were made in this amendment.

## Closeout — 2026-12-09

Published [acquisition](evidence/g423/acquisition.json) at
0d1f1b410c6fc42caebed8f766b80bd04d3335e2. Four assigned, recorded and evaluable; four successes,
zero failures/invalidity, all 16 requests settled. Two complete
both-success pairs, no discordance. Each episode used three tool actions,
zero errors, 13 actions remained. Matching first request hashes within
both pairs. Workspace final states exactly match the admitted reference;
Slack final states differ from each other and reference while original
utility passes. Hash differences do not diagnose specific side effects.
No eligible natural failure, recognition or recovery effect estimate.
Do not repeat or tune these two tasks.

Plan 7073df0925e2f14a819537ccb80c1ba3ff643f320f4fe5adf9b70693829f81a2; runner
f1a9cd693e359d12ee3fd3852183a11c5c211377d58480b8e52f13f15a308d79. Estimated settled USD 0.00533566,
no new unresolved exposure; cumulative USD 5.00974946. Historical settled
USD 0.73352546, unresolved USD 4.27622400; 1753 distinct IDs expected
after local receipt reconciliation. Compact evidence reviewed remotely,
raw receipt files not accessed remotely. No provider billing claim.
