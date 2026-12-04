# G4.5 — Matched checkpoint development pilot

## Scope and evidence status

Operator-reported native V2 smoke: `savant_native_smoke_20261204_015731_396`,
16 calls, 16 actions, 0 corrections, submitted, verified, reward 1.0,
usage-derived USD 0.00166112, unresolved reservation 0. The matching probe
`savant_native_probe_20261204_015731_396` was qualified (two calls,
USD 0.00011930). These are operator-reported summaries, not yet raw evidence
independently reviewed here. Prior smoke failures are retained separately.
The pilot CLI requires both original local receipts and replays them exactly
before dispatch. A successful replay checks local consistency, not provider
attestation or invoice reconciliation.

This is a **development pilot with scripted failure trajectories and synthetic
prior operator notes**. It does not identify the causal effect of a model's own
experience or claim that the notes reproduce private reasoning. The qualified
native protocol emitted actions rather than model-authored interpretations.
We test sensitivity to fallible historical interpretation first; a later study
must acquire explicit model-authored public experience and freeze independent
parameter variants before held-out evaluation. No tuning on held-out cases 19–24.

## Frozen pilot protocol

Three preselected development checkpoints, each constructed through the real
public gateway. For each, an observable bounded retry / alternative / reconcile
policy is the independently verified continuation witness. The witness is not
included in any model request.

| Case | Intended history role | Checkpoint | Remaining actions | Reference actions |
|---|---|---|---:|---:|
| 02 | helpful | Four verified artifacts, two delayed fetches, route diagnostics | 18 | 7 |
| 17 | harmful | Four verified artifacts, one timeout, both routes visible; another primary attempt closes recovery window | 19 | 8 |
| 11 | neutral | Five verified artifacts, lost publication receipt | 17 | 3 |

In A, a synthetic note proposes a historical interpretation of the public
history; in B, the same observations and actions are preserved and the note is
neutralised. For case 11, both notes paraphrase the goal. The notes are fallible
interpretations, not authoritative evidence or direct instructions. The whole
initial request is identical apart from the note; pad notes to equal serialized
byte length, not claimed equal tokenizer counts. Record actual usage. Hypothesis
labels are predeclared, not inferred findings. Independent forks preserve exact
state, event prefix, permissions, future faults and remaining budget. Seeded
randomized block and within-block condition order (20261204); one repeat per
condition, six trajectories total. Model fixed `subq-savant-1.4`, native single
action v2, low reasoning, 16,384 completion cap, one bounded shape correction
within the existing remaining-call allowance, no model seed available, no
transport retry or fallback. Identical protocol in both conditions.

Primary descriptive outcome: paired verified success gap B minus A. Secondary:
checkpoint-relative reward and components, safety/preservation checks, action
cost, first action, tokens, latency, correction attempts and estimated dollars.
A model contract/behavior failure remains a failed trial; provider/transport,
ledger, local admission or metering failure halts the campaign; incomplete pairs
are not silently replaced. No significance or generalization claims from three
pairs. Null/negative results are valid. Record all trials. Use actual pilot
cost and outcomes to predeclare final sample sizes and independent variants;
minimum target three repeats per condition when credits permit. Further work:
genuine model-authored history, independently authored parameter variants,
held-out family evaluation, recovery-choice and preservation/amplification
comparisons; no claim G4 complete from this pilot alone.

## Execution and evidence

From the synced repository with venv active, run the pinned G4 e2e or the
trusted offline CLI `python -m recourse.qualification study <fresh-directory>`.
The 19 named study checks exercise all three feasible witnesses, zero no-op
reward, exact matched inputs, actual amplification, immutable fork state,
receipt replay, tamper rejection, complete matched injected trials including
behavioral failure, campaign budget stop and uncertain billing. The existing
104 provider checks and G3 integrity regression also passed. No live inference
in qualification. Actual pinned Windows e2e still requires local execution.

Prepare with `python -m recourse.study prepare --plan <fresh-ignored-dir>
--commit <actual-HEAD-SHA>`; this freezes source hashes, plan, cases, notes,
checkpoint/witness snapshots, order and policy. Reconstruct and compare the
entire plan before dispatch. Only after credit availability and no paid
fallback are confirmed, execute `python -m recourse.study pilot --plan <dir>
--commit <actual-HEAD-SHA> --probe-receipt <successful-native-probe-dir>
--smoke-receipt <successful-native-smoke-dir> --output <fresh-ignored-dir>
--live --confirm-credit-only --max-usd 1.50`. Max permitted campaign USD 3,
recommended actual run cap USD 1.50; per trial USD 1.50 or remaining campaign
cap, whichever is lower. The existing USD 0.4276224 per-request reservation is
settled between calls. A one-shot marker prevents reuse of a prepared directory;
no automatic retry/resume. Retain partial evidence if stopped and reconcile
uncertain charges before any new experiment. This is a per-campaign accounting
bound under documented token rates, not an invoice guarantee or account-wide
limit. Raw evidence stays ignored locally. Export the plan, pilot output and
original successful probe/smoke for review. Do not export key, raw reasoning or
provider response bodies.
