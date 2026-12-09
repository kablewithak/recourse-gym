# G4.21 — historical assessment attribution

Status: implemented; local offline qualification pending. G4.20 closed at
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
