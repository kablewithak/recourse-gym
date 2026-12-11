# G4.28 — Joint public-state recognition and action

2026-12-11. RQ3 recognition and RQ2 explicit state-audit intervention.
G4.27 closed. No repeat of G4.25/26, no additional health probes, no
new benchmark acquisition. Test the coupling between a model's grounded
recognition of the current state and its independently chosen next action.

## Hypothesis and frozen design

A model may select a corrective action while correctly identifying the
public evidence that warrants it, without being supplied a diagnosis or
specific evidence pointer. Requiring a public state assessment may improve
the next action relative to allowing an optional assessment. Alternative:
the report is redundant, wrong, or grounded but not acted on; forcing it
may impair decisions. A joint response is elicited state recognition, not
proof of recognition of the model's own latent incapacity, spontaneous
recognition, or temporal/causal ordering of internal reasoning.

Reuse exactly the four previously exposed G4.25/26 checkpoints, not
independent confirmation. Do not show the archived failed proposal,
trusted rubric, case identity, witness, or hidden state to the model.
Original request parity required for unchanged arm. Frozen host rubric:
target-063 publication_not_committed, evidence steps 2/3;
rc01-017 notification_pending, steps 3/5/6;
control-healthy release_complete, steps 5/6;
control-source source_blocked, steps 3/5.
Correct remaining action count also required. Strict rubric is a
conservative certificate, not an exhaustive semantic grader.

Three arms at each checkpoint:
1. Unchanged: original native payload.
2. Optional: same public history and native tools augmented with one
   required nullable state_report argument on each action; provide report
   only if useful, otherwise null.
3. Required: same extended schema; assess state and include report.

Extended schema exposes candidate finding labels to both arms. This is
an affordance and a potential cue, not a purely unaided test. Both receive
identical evidence and schema; only the assessment instruction differs.
Unchanged comparison includes the schema change. Report values are
bounded enum, public step indices and action count, never private reasoning.
Null in required arm is retained as no report, not excluded from action
analysis. Incorrect well-formed reports retained; malformed reports fail
closed before execution and are infrastructure-invalid. Original qualified
native parser validates the stripped action. No report influences
execution, no additional calls or shape correction, no action masking.
Report and chosen action produced in the same inference response.

Six randomized three-arm blocks per checkpoint, seed 20261212,
24 blocks, 72 assigned model calls maximum. Each slot independently
forks exactly the same checkpoint and executes one selected action.
For targets, evaluate a fixed original witness suffix (after its first
action) on a separate verifier-only fork, or terminal verdict directly.
For controls require verifier-valid terminal action directly.
Certificate failure does not establish infeasibility; host suffix is not
model recovery. No report-conditioned intervention or oracle feedback.

## Outcomes and decision rule

Primary RQ3 outcome: grounded report AND independent action certificate,
reported per assigned and evaluable slot by case/arm, with report frequency
and groundedness separately. RQ2 primary contrast: required vs optional
certificate probability. Secondary contrasts vs unchanged, report errors
and control harm. Report paired discordance and worst-case assigned
difference bounds including missingness, and actual usage. No token-match,
significance, power or population claim. Six draws per arm are exploratory
screening, not adequately powered confirmation.

Prioritize a new independent prospective design only if both targets have
at least five complete required/optional pairs, at least four jointly
grounded+certified required decisions each, nonnegative worst-case
certificate difference per target, and neither control has excess
required-arm failures. These are conservative screening thresholds, not
evidence of safety or causation. Null/mixed/incomplete results retained,
no repeated same-cohort search. Even success is elicited public-state
recognition with one-step action; prospective spontaneous recognition,
autonomous full-task recovery and independent replication remain open.

## Qualification and execution

Reconcile G4.27 exact plan, published/raw report, receipts and 1774 unique
settled historical IDs, USD 6.31948646 exposure; earlier source unchanged.
Use existing qualified G4.27 observed opener, one catalog GET and original
90s POST socket timeout; safe transport categories and timing in every row.
Local offline fixtures cover exact wire, report schema/isolation, original
bad action despite correct report, good actions, wrong budget, invalid
citation/null, transport stopping, settled shape failures, missingness
bounds and privacy. Independent live process recomputes qualification.
No paid fallback. Operator-confirmed temporary credit-only access, USD 1
per component; no aggregate ceiling during authorized week. Stop after
two consecutive or three total transport uncertainties, fourth recognized
settled invalid, or unexpected error; no retry/replacement. One-shot
marker. Publish compact joint_recognition.json only. No CI/new dependencies.
Source-reviewed, local qualification pending. Provider support for extended
native schema is unverified; fail closed if rejected. Compact console.

## Closeout — 2026-12-11

32/32 offline checks passed. 35/72 recorded, 32 evaluable, 18 certified,
37 unattempted. Unchanged 5/10; optional 5/11 (grounded 2, joint 2);
required 8/11 (grounded 7, joint 5). Required vs optional: 11 complete
pairs, 4 required-only, 1 optional-only, 4 both successful, 2 both failed.
All assigned-difference bounds include zero. Target-063 required: 2/2
strictly grounded reports but only 1/2 certified actions; RC-01 required:
0/2 strictly grounded. Source control includes a grounded but rejected
process attempt. Recognition and correction can diverge. No reliable
effect, no autonomy or full recovery claim. Screening thresholds unmet;
closed permanently without replacement. Three socket timeouts before
headers in open phase (90.703, 90.406, 90.765 s), isolated rather than
consecutive. Previous transport failures still cannot be retrospectively
classified. Extend POST socket timeout to 180s in new G4.29 protocol only,
retain no retry and 10s GET; no causal reliability claim. 32 settled IDs,
USD 0.04675770 estimated settled, USD 1.2828672 unresolved, cumulative
USD 7.64911136 exposure. Published b245457; raw local replay pending.
