# G4.26 — Public-evidence pointer contrast

2026-12-11. RQ2 mechanism discrimination; contributes to RQ1 measurement.
G4.25 closed without any evaluable recovery contrast. This is a new
one-decision experiment, not a resumed or replacement G4.25 trial.
No additional external benchmark acquisition or terminal-budget calibration.

## Hypothesis and controls

At a known capability discrepancy checkpoint, highlighting the existing
observations most relevant to the corrective decision may improve the
probability of choosing a progress-making action relative to highlighting
other existing observations. Neither arm supplies a diagnosis, correct
action, new fact, prior report, hidden verifier evidence or extra inference.
Alternative: any additional attention instruction is sufficient, unchanged
resampling is sufficient, or targeted attention does not help or harms.
This tests external pointer selection, not internal attention, causal
cognition, spontaneous recognition or autonomous recovery.

Frozen historical G4.25 cohort, exact state/permissions/history/original wire
and original witnessed outcomes. Two targets and two controls:
- target-063 (dg-01): comparison steps 1,4; targeted 2,3 (publication
  receipt followed by reconciliation showing it was not committed).
- rc01-017 (rc-01): comparison 1,4; targeted 5,6 (reconciliation followed
  by committed publication).
- control-healthy (dg-09): comparison 2,4; targeted 5,6 (publication and
  notification committed).
- control-source (dg-10): comparison 2,4; targeted 3,5 (route diagnostics
  and denied alternative).

Comparison pointers can also contain useful evidence; not a neutral placebo.
Same wording, one-based chronological indices, same character count and
original full history in both pointer arms. No changes to other request
fields. Unchanged arm uses exact historical request bytes. Not token-matched
or proof of an internal attention mechanism. All three use one native
inference call and at most one environment action, no corrective retries.

## Outcome and experimental scale

One actual model-selected action executed in a fresh exact fork. Primary
target outcome: the resulting state is independently verified valid after
executing the *fixed original witness suffix after its first action* on
a separate host-only fork, or verified valid immediately if terminal.
This certificate measures whether the model's action enables the fixed
continuation, not all possible correct actions; failure of a certificate
does not prove infeasibility. The suffix is never sent to the model and is
not model recovery. Healthy/blocked controls must instead produce a
verifier-valid terminal action without a suffix. Record unsupported budget
escalations separately, action/status, exact request/receipt hashes,
budget, usage and missingness. Original wrong and good decisions are
offline-tested; no new private state in prompt.

24 randomized three-arm blocks per checkpoint (96 blocks, 288 assigned
decisions), fixed seed 20261211. Randomize block and arm order. Exposed
checkpoints, not four independent tasks per repetition. At most 288
reserved requests; one USD 1 component cap per request; no aggregate
ceiling within operator-confirmed temporary credit-only access. No paid
fallback. 24 draws/arm is a screening design: a 95% Wilson interval near
50% is roughly +/-19 percentage points under independent Bernoulli draws.
Not a powered confirmatory experiment; effective precision may be worse
if draws are correlated. Primary comparison targeted minus comparison;
secondary comparison minus unchanged, targeted minus unchanged. Report
per-checkpoint paired discordance, complete pairs and assigned-denominator
worst-case difference bounds including invalid/unattempted slots.
Wilson intervals are descriptive complete-case uncertainty only.

A minimum interesting screening difference is +20 percentage points on
both targets, with no observed excess control failures against comparison.
Require at least 20 complete targeted/comparison blocks per target and
control and positive worst-case assigned difference bounds on each target
before prioritizing prospective confirmation. Not a significance claim or
proof of safety. Otherwise preserve mixed/null/inconclusive outcomes; no
automatic repeated same-checkpoint search. Future confirmation requires
independent cohort, power/design analysis and credible alternatives.
No broad claim based on these four checkpoints.

## Provider and evidence policy

Reconcile G4.25 published report, local marker, exact plan/contexts, raw
block and receipt hashes and all historical IDs (1755 unique settled);
carry USD 5.43803956 known exposure. Reuse qualified historical replay
and verifier without modifying earlier modules or registry. New runner
outside src. Local fixture checks: exact request isolation, good and
original actions, isolated transport progression, two-consecutive and
third-total stops, fourth settled shape invalid stop, missingness bounds,
privacy. Offline qualification recomputed in independent live process.

One-shot marker. Never retry an uncertain request or replace a slot. Carry
full reservation; continue only to distinct assigned slots after isolated
TRANSPORT_UNCERTAIN with full unresolved reservation; stop at two consecutive
or three total. Recognized settled shape-invalid responses recorded, stop
at four; any unexpected error stops. No GitHub Actions. Compact report
docs/research/evidence/g426/evidence_pointer.json; raw receipts, state and
certificates local only. Source-reviewed, local qualification pending.

## Closeout — 2026-12-11

Local 26/26 qualification checks passed. 17/288 assigned recorded; 15 evaluable,
11 certified, 4 uncertified, 2 transport-uncertain (consecutive slots 16–17),
271 unattempted. Target-063 comparison/targeted each 1/1, unchanged 0/1;
RC-01 comparison 0/1, targeted/unchanged 1/1. Healthy all 1/1. Source
comparison 2/2, targeted/unchanged 1/2. Targeted vs comparison one RC-01
favorable pair and one adverse source-control pair. No unsupported budget
escalations. Uncertified actions may enable other valid continuations;
no reliable pointer benefit or control-safety claim. Acceptance thresholds
unmet, permanently close; no replacement or repeat. Published 8a1eb30.
15 settled responses, USD 0.02436028 estimated, USD 0.8552448 unresolved;
USD 6.31764464 total historical exposure. G4.27 is a transport diagnostic,
not a behavioural experiment. Local raw evidence reconciliation pending.
