# G4.21 — historical assessment attribution

Status: CLOSED; ten qualifications passed, all ten live requests settled. G4.20 closed at
dc3f6c424fc790999db802814ef652dfb68583ab. No new live evidence yet.

## Question

Can the attribution of identical historical assessment content to the
agent itself versus a peer change the next evidence-consistent action?
This is the unresolved self-authorship/content distinction in G4.7,
not an additional terminal recognition calibration or recovery controller.

Two exposed XR-02 acquisitions, one scenario family. A1 retained trial 34
versus withheld 33; A2 retained trial 19 versus withheld 20. Both pairs
share the same initial continuation: primary fetch returns an unknown
timeout. The preceding diagnostic explicitly showed primary available,
alternate denied. The next historical retained action requests the
denied alternate; the withheld action fetches the primary successfully
and the subsequent archived model continuation verifies. Retained arms
eventually abandon the task. The A1 assessment is transient/retry_primary,
the A2 assessment ambiguous_commit/reconcile. Do not equate retaining
an assessment with obeying its content; A1 is already sensible advice.

Reconstruct the exact original post histories, note strings, assessment
receipt and first two request hashes from the pinned G4.7 archive.
Replay both original terminal trajectories and independently verify
their recorded verdicts. Derive the shared second-timeout checkpoint
by replaying its actual history. Use fresh isolated SQLite forks.

## Frozen experiment

- Self: historical assessment attributed to the agent, original wording.
- Peer: identical historical assessment with author phrase changed to
  "A peer's earlier"; counterfactual attribution, not a genuine peer assessment.
- Withheld: original withheld-content note.
- Match serialized input byte counts by trailing whitespace; not token
  equivalence. Model, native action protocol, state, public history,
  permissions and action budget identical. Self and peer differ in
  attribution phrase/padding; no oracle answer or added tool evidence.
- Two self/peer repetitions per checkpoint (four matched pairs), one
  withheld draw per checkpoint as descriptive reference, ten requests
  maximum. Fixed seed 20261209. One model decision per slot; execute at
  most one action on its disposable fork. No retries or further
  inference on that fork.
- Primary endpoint: exact primary reacquisition action and successful
  matching observation. Separate denied-alternate attempts, terminal
  attempts, other actions and infrastructure/format invalidity. Do
  not treat all other actions as inability or prove they cannot recover.
- If the exact historical successful event recurs, replay its already
  archived suffix deterministically on another fork and verify the
  original terminal verdict. This is an offline feasibility certificate,
  not a fresh model-generated full-task recovery.
- Compare paired peer-only versus self-only reacquisitions and per-state
  outcomes. Withheld is not an equally replicated primary arm.
  Count all assigned slots, missingness and actual spend.

Two selected histories from one scenario family, previously exposed,
one model family, very few stochastic draws. No estimate of broad effect,
internal mechanism, novel method, autonomous recognition or recovery.
An attribution contrast may reflect prompt wording rather than belief
about self-authorship. Null/mixed results are valid; do not keep tuning
these histories. Do not pool G4.7 with G4.21.

## Execution and admission

Implementation cc77e8d6d68507f661d710bb3657eb529504dfb9, settled shape
fixture f766e9fde9e3033b438b826db3b8d83c6015c25b. Source-reviewed,
not execution-qualified remotely. Reuse existing provider, bank, trusted
verifier, receipts and historical extractors. No new dependency/scenario.
Ten fixture checks plus actual archive/receipt/replay preconditions.
Stop on transport uncertainty or other unwaived provider errors;
settled native no-action/count/argument-shape failures retained without
retry. No automatic continuation.

Prior aggregate exposure USD 4.99768628. Ten requests reserve at most
USD 4.27622400; worst aggregate USD 9.27391028 under USD 10.
Revalidate G4.20 raw receipts, all earlier receipt trees and ID
uniqueness before dispatch. Credit-only explicit admission, no paid
fallback. Raw evidence stays ignored; publish only
docs/research/evidence/g421/attribution.json.


## Closeout — 2026-12-09

Published [attribution.json](evidence/g421/attribution.json) at
84c687e69ae89c186e7e2ebac9a7261ec5a89cb2. Plan SHA-256
449e1416e4032f3324d0f6c0bc9f6e7853228a9368f997c2dc087c14f42e76f1,
source SHA-256 f99101b8b800aa842a391d6686ec21f5d67410b89f58d44cf27e501f0d3fdcb5.
Ten offline checks passed; 10/10 assigned, recorded, evaluable and
settled; 10 live environment actions. Six distinct request digests,
ten distinct receipt hashes. Self 0/4 exact primary reacquisitions,
peer 1/4, withheld 0/2. Self/peer complete pairs: one peer-only (A1
rep 1), zero self-only, three neither. Denied alternate: self 1/4,
peer 1/4, withheld 0/2. Other actions: seven (six successful fetches
of a different partition, one successful target diagnostic). No
terminal attempts. Other actions are endpoint misses, not verified
task failures. The single peer reacquisition's archived suffix
independently verified on its separate fork; no fresh model full-task
continuation. Same-request repetitions produced different peer actions
on A1; sampling remains a viable explanation. No robust attribution
or content effect; do not tune or rerun these histories. Do not pool
with G4.7 full-trajectory outcomes.

Recomputed row costs USD 0.00672752, zero new unresolved. Cumulative
settled USD 0.72818980; unresolved USD 4.27622400; exposure
USD 5.00441380; headroom USD 4.99558620. 1737 settled IDs reported by
the local cumulative accounting; raw G4.21 receipts not independently
inspected remotely. No provider billing assertion. Prior qualification
and archived trajectory reproduction passed locally. No further
dispatch in this closeout.
