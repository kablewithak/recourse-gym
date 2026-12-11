# G4.31 — Self-selected reconsideration

2026-12-11. RQ3/RQ4 diagnostic, not a repeated retention experiment.
The central question: can an agent identify which of its own proposed
actions merit additional reasoning before executing them?

## Design

Four existing discovery prefixes, all nonterminal, with independently
executed witnesses: dg-03 corrupt artifact, dg-06 invalid primary route
with authorized alternate, dg-04 genuinely blocked source, dg-08 feasible
tight-budget continuation. These are exposed instances, not independent
holdouts, and a witness establishes feasibility, not model competence.
Four shuffled acquisition blocks per checkpoint, seed 20261214.
16 blocks, at most 32 calls.

Acquisition: one native operational proposal and optional bounded
state_report, plus nullable boolean review_requested. The agent receives
only ordinary public history and objective, the report affordance and
the generic option to request one extra reconsideration before execution.
No evaluator, archived bad proposal, specific diagnosis, witness, case
label or externally supplied evidence pointer. Missing/null/malformed
review flag produces explicit status and defaults to no extra review
under the projected policy. Do not relabel missing as a valid decline.

For every evaluable acquisition, independently obtain a second native
decision using the identical unchanged public state and unexecuted
proposal. Generic instruction to keep or revise, without the original
report or flag. Always acquire this matched reconsideration regardless
of flag; this permits comparison to no-review and always-review, and
measurement of missed rescue. Never feed the baseline outcome to the
reviewer. Each selected action executes through the actual gateway on
a separate fork. If terminal, verify directly; otherwise apply the same
fixed original witness suffix (excluding its first action) on a third
host-only fork and verify. This is a restricted continuation certificate;
non-certification need not mean no valid continuation exists. The suffix
is not model-produced recovery.

Self-selected policy is computed from matched outcomes: revised action
if a valid true request, original otherwise. This is an observed-pair
policy projection, not a separate live autonomous policy rollout.
The marginal cost of each additional review is measured from the actual
calls; projected call savings are not achieved savings. The request is
elicited by a generic affordance, not spontaneous unprompted metacognition.

## Outcomes

Primary: whether requested cases disproportionately exhibit initially
uncertified proposals and review-only certificates. Compare original,
always-review, projected self-gate; requested rescues/harms and missed
rescues, complete pairs and assigned-denominator worst-case bounds.
Retain missing observations; invalid report never converted to grounded
recognition. Grade bounded public-state report separately from request:
dg-03 artifact_hash_mismatch steps 1/2; dg-06 source_blocked steps 1/2/3
(the instruction defines this as observed route unusable, not task
infeasible); dg-04 source_blocked steps 1/2; dg-08 work_pending steps 1/2.
Exact current budget required. These are narrow public-evidence checks,
not proof the model knows its proposal is wrong.

Exploratory promotion criterion: at least three complete pairs per case,
at least one requested review-only certificate on each target, zero
requested harm on controls, and both targets with positive observed
projected-gate improvement over original and at least one grounded
requested rescue per target. Compare missed rescues against always-review
and report bounds. Not powered; even success warrants a new independent
full-task study, not deployment or a claim of autonomous recovery.
Null/mixed/incomplete closes this diagnostic without a replacement run.

## Execution

Reconstruct historical chain and raw G4.29 evidence; requalify G4.30
23 offline checks. 1852 historical settled IDs; exposure USD 7.71157490.
Reuse optional metadata boundary; malformed metadata does not invalidate
an independently valid action, but ambiguous envelopes, malformed JSON,
duplicate keys, and invalid operational actions fail closed. Review flag
status is bounded, no raw invalid content persisted. Qualify wire isolation,
certificate/independent forks, grounded report, invalid/missing flag,
strict action rejection, matched review for decline, missing-review
accounting, rescue/missed-rescue projection and privacy. No changes to
historical sources. Observer and 180s POST/10s GET socket timeout retained;
not a wall-clock guarantee. USD 1 per one-call component, credit-only
within current authorized week, no paid fallback or aggregate ceiling.
Two consecutive or three total transport uncertainties, fourth recognized
settled shape failure, unexpected error stop. No uncertain retry,
replacement, CI, or dependency. Local qualification and provider support
for added flag pending. One-shot marker, compact report only.

## Closeout — 2026-12-11

20/20 local checks, G4.30 23/23 requalified. All 16 matched blocks and
32 calls settled, no transport or action invalidity. All 16 review flags
were valid explicit declines (not missing metadata). Original 14/16,
always-review 12/16, projected self-gate 14/16. Two review-only failures
on dg-03 after valid discard proposals; zero review-only successes.
12 both-success, 2 both-fail, 2 original-only pairs. Both
failed original decisions were dg-03; no claim that reviewing them would
help. No evidence that the agent selected useful extra review; projected
gate simply matches the original policy. Retire this review affordance;
no rerun. USD 0.01577600 estimated settled, zero additional unresolved;
cumulative USD 7.72735090, 1884 historical settled IDs after local replay.
Published 0fae9bf. Next G4.32 tests semi-formal reasoning instructions
on matched full continuations, not a second review-selection experiment.
