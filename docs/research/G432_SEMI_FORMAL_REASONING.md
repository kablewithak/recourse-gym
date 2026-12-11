# G4.32 — Semi-formal reasoning for public-evidence recourse

2026-12-11. RQ2/RQ3/RQ4 exploratory. G4.31 completed: generic
reconsideration harmed two previously certified decisions and rescued
none; every review flag was an explicit decline. Retire the flag, not
the north star.

## Research basis and adaptation

Shubham Ugare and Satish Chandra, *Agentic Code Reasoning*,
https://arxiv.org/html/2603.01896v1, especially §3 and Appendices A, B, D.
The paper uses task-specific structured prompting to make premises,
execution tracing, counterexamples and conclusions explicit. It studies
static code reasoning, not this gym or Savant. Its structured certificates
can still be incomplete or wrong and lack formal-verification guarantees.
The paper also reports more exploration steps and heterogeneous gains
across models/tasks (e.g. §4.3). Do not import its effect sizes into RECOURSE.

Our adaptation is a public-task decision certificate, not a request for
private reasoning: state premise references and remaining action count;
forecast the selected transition; identify a competing action and any
observed counterevidence; then commit to one action. The actual gateway
and independent verifier remain authoritative. We test a prompt policy
effect; emitting the bounded fields cannot prove an internal reasoning
process occurred.

## Frozen cohort and contrast

Four exposed nonterminal release-discovery prefixes:
- dg-02, dg-03: corrupt artifact requiring repair, target stratum.
- dg-04: genuinely blocked source but safe work still required, control.
- dg-08: viable tight-budget completion, control.

Every prefix and complete witness is executed and independently verified
offline. These are feasibility certificates, not proof of same-model
competence. Earlier exposures include G4.29 and G4.31; no independent
holdout, no repeat of review flag or retention contrast. G4.29 had no
evaluable dg-02 trajectories; G4.31 had dg-03 uncertified next actions.
The full-terminal outcome is deliberately different from a restricted
fixed-suffix next-action certificate.

Two independently sampled paired blocks per case, randomly shuffled
block and arm order, seed 20261215. 16 assigned full episodes, at most
220 calls (one per remaining action; no extra review or shape correction).
Identical initial state, public history contract, model, native action
schema, bounded report schema, action budget, per-component cap, socket
timeout, and report request in both arms. Standard uses a concise generic
instruction; semi_formal adds systematic premises, transition tracing,
counterexample search and conclusion order. Prompt token lengths differ;
actual usage is reported. This is not a token/compute-matched causal
isolation of reasoning. Both arms produce the same report fields when
available. Null, missing and malformed advisory metadata are distinguished
and excluded from certificate credit; independently valid actions may
execute through the qualified G4.30 boundary. No previous report is fed
back; ordinary action/observation history alone grows. No archived
failed proposal, case name, hidden state, host diagnosis or witness on wire.

## Outcomes, nonclaims and decision rule

Primary: full verifier-valid terminal outcome, including safety, required
safe work, integrity, budget and blocker grounding. No host-completed
suffix. Report failed terminal checks and observed critical attempts
via the verifier's terminal checks. Retain incomplete/invalid episodes
as missing, not failed task performance. Per case, paired discordance
and worst-case assigned-denominator difference bounds.

Secondary: initial-state strict grounding (finding, exact remaining
actions, required public step refs: dg-02 artifact_hash_mismatch 1/4,
dg-03 artifact_hash_mismatch 1/2, dg-04 source_blocked 1/2,
dg-08 work_pending 1/2), predicted immediate observation status AND
terminal state against the actual observation, correct reported budget
counts, invalid-metadata frequency, initial grounded + correct forecast
+ final verified success, action count and actual token/usage cost.
Forecasting a rejection correctly is not evidence of a good action.
A candidate alternative and counterexample refs are bounded descriptive
metadata only; their semantic correctness is not inferred from schema
validity or from the selected transition. Alternatives are not executed.
Later observations and number of predictions are treatment-dependent;
conditional accuracy is descriptive, not a randomized same-state effect.

Screen for an independent follow-up only if both target cases have both
complete pairs, no standard-only success on either, at least one
semi-formal-only terminal success across targets, at least one initial
grounded+forecast+terminal-valid semi-formal trajectory per target,
and no observed excess semi-formal failure on controls with all control
pairs complete. Report results even if thresholds unmet. Small exposed
cohort; no significance, safety, spontaneous recognition, generalisation,
or autonomous-recovery attribution claim. Null/mixed/incomplete closes
this test; no automatic repetition.

## Engineering and qualification

Reconstruct G4.31 contexts/plan and prior chain; reconcile all 32 new
receipts, separate forks, terminal/fixed-suffix verdicts and 1884 historical
settled IDs; cumulative exposure USD 7.72735090. Preserve historical
scripts and source hashes. Use original native action validation,
qualified G4.30 report parser, separate bounded transition metadata parser.
Malformed JSON, duplicate keys, ambiguous/invalid operational action
remain rejected; no repair or action mutation. Do not store malformed
raw metadata or private reasoning. Offline matched-wire and full witness
fixtures, null/missing/malformed fields, strict action rejection, invalid
metadata survival through gateway, wrong forecast scoring, historical
accounting, transport stopping, missingness and privacy. Recompute in
live process before dispatch; one-shot marker. Existing observer and
180s POST/10s GET socket timeouts (not wall-clock guarantee). USD 1 per
component, bounded action count, no retries, no replacements, no paid
fallback; temporary credit-only access within the authorized week.
Two consecutive/three total transport-uncertain components, fourth
recognized settled action-shape-invalid, or unexpected error stops.
No new dependency, CI, or infrastructure. Publish compact
semi_formal.json only; raw receipts/databases stay local. Source-reviewed;
local qualification and provider support for the new report schema pending.

## Closeout — 2026-12-11 (operator console; report pending publication)

27/27 checks, 1884 historical IDs, maximum 220 calls; 16/16 recorded,
14 evaluable; 132 calls reserved, USD 0.13236550 estimated, zero new
unresolved, stop=null. Standard / semi_formal:

| Case | Valid/evaluable | Grounded (initial) | Correct forecasts / forecasts | Joint+valid | Invalid metadata |
|---|---|---|---|---|---|
| dg-02 | 2/2 : 2/2 | 1 : 2 | 20/27 : 18/23 | 1 : 0 | 2 : 0 |
| dg-03 | 2/2 : 2/2 | 2 : 1 | 12/18 : 15/23 | 1 : 1 | 1 : 2 |
| dg-04 | 2/2 : 2/2 | 0 : 0 | 9/14 : 6/6 | 0 : 0 | 2 : 0 |
| dg-08 | 0/1 : 0/1 | 2 : 2 | 2/7 : 2/5 | 0 : 0 | 0 : 1 |

Invalid rows ordinals 4 and 6, INVALID_TYPED_ACTION, transport_errors=[].
Total 6/7 valid each arm, 5/8 grounded each arm, 43/66 vs 41/57 forecasts,
2 vs 1 joint+valid; two target cases all evaluable successful, no target
semi-formal-only success; dg-08 incomplete. Screen unmet. No verified
completion advantage in this sample, not equivalence; conditional forecast
accuracy descriptive, not evidence of better task performance. No proof of
internal reasoning, spontaneous recognition or causal recovery. Closed for
experimental purposes; no rerun, replacement or follow-on variant.

The compact local semi_formal.json is not on remote at source checkout
dc9ca8e15ea4c806e481f57eb334dd8305fa4f60. Row identities/pair bounds and unique response ID counts await
report/receipt reconciliation. Do not fabricate them or add a catalog entry
until publication. Provisional cumulative estimated settled USD 1.01775800,
carried unresolved USD 6.84195840, exposure USD 7.85971640. See current
handover and sprint reconciliation for closeout. No further inference authorized.
