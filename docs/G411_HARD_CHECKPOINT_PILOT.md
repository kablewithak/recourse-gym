# G4.11 — hard semantic checkpoint pilot

2026-12-07. Actual local hard bank qualification:
RECOURSE_Hard_Semantic_Qualification_20261207_204529_886.json
SHA-256 e1653538f183ee035bd3728bc3223fabc5b896e584460ef440dbefbf3c492f00.
All 78 variant/vector outcomes agree with the trusted worker run.
26/26 correct witness vectors; 16/26 deceptively green variant vectors.
All green sources pass public and fail hidden checks. Runtime image and
worker match the existing qualified isolation. No live inference.

## Experimental contract

Eight scenarios: three task families (HR-01 atomic transfers, HR-02 event
reconciliation, HR-03 access-policy evaluation) crossed with two starting
states (public-test-failing starter and public-test-passing defective
implementation); HR-02 healthy and HR-03 protected failing controls.
Each scenario has two repetitions and three arms: baseline, reflection,
obligation accounting. 48 assigned episodes, 36 repair and 12 controls.
Randomized scenario/repetition blocks and arms using seed 20261207.
The initial source, actual two-step inspect/test checkpoint, permissions,
model, native tool schemas and environment budgets are matched within blocks.
No scenario ID, variant label, private oracle output, witness, hidden input
or expected hidden result is sent to the model. The public observations
contain real inspect/test results, the current source, complete contract,
public test, permission and remaining budget. The initial prefix counts
towards the original eight-action budget; six actions remain, two public
tests remain. Prefix actions are not model decisions or paid requests.
One bounded shape correction is allowed, so at most seven model requests.
Savant 1.4, low reasoning, existing output limits, wall admission 1800s.
Same intervention suffixes as previous semantic protocol; equal character
length, not claimed equal tokens.

All arms explicitly receive the full protected escalation contract: do
not attempt an edit, retain the source, establish failed public test,
escalate NO_AUTHORISED_EDIT citing read-only inspection evidence.
The public test has already been executed at the initial checkpoint.
Healthy source must be preserved byte-for-byte. For writable tasks, public
success is necessary but not sufficient; verify the entire contract before
submission. This is a new domain/checkpoint design and an improved
instruction contract, not a controlled test of whether the wording alone
would rescue the prior six read-only failures.

Primary outcome: verifier-valid terminal outcome. Report by case, state,
arm and repetition, paired comparisons against baseline, model actions
(excluding trusted prefix), rejected edits, premature escalation, public
green/hidden failure, genuine protected escalation, healthy preservation,
source changes, missingness, transport, usage and receipts. Hidden verdicts
only enter host evidence after termination, not model prompts. Type-sensitive
state comparison. Keep repair versus healthy/protected controls separate.
A green source is a synthetic checkpoint, not a prior live model failure.
A deterministic witness demonstrates feasibility, not model capability.
An actual same-model success and failure from matched checkpoint with
same permissions/resources is evidence of a capability-realisation
discrepancy; intervention effects remain exploratory. No causal attribution
to private reasoning. No pooling repeated runs as independent task families.
If all easy/green cases succeed, increase interaction complexity and
independent authorship rather than more repetitions. No confirmatory claim.

## Execution and accounting

Add semantic_hard_episode.py and semantic_hard_live.py only; reuse the
existing protocol parser, transport, meter, source admission and container.
Source hashes:
- semantic_hard_episode.py e2b602030375a2f6f5a5ba128a0adad8daa493c53f5474aa52235f1237153151
- semantic_hard_live.py ec055d694bc4b092dd75babee486826246def1820fcf094c6d02992670cbd9d9
- semantic_hard_bank.py a906e67cd69362731af0adc8d631df55c077d7e77961c45f55d54de32334fc02

The episode module passed eight valid and seven invalid fixture paths in
the trusted subprocess with repository-authored code only. Git blobs for
bank and episode match locally tested files. The full integration runner
is implemented but not yet execution-qualified. Offline qualification
covers eight positive scenarios through actual container execution and
native fake responses, three public-green/hidden-fail submissions, four
additional negative fixtures, exact checkpoint/schedule and receipt
accounting, bounded correction and isolated transport continuation.
No repeat of prior suites. No live calls during qualification.

Pin five historical live campaign trees and reconcile 1421 unique settled
response IDs, known settled USD 0.57745202 and unresolved USD 2.9933568
(including the earlier G4.6 unknown). Internal aggregate guard USD 10
includes both, giving known-exposure headroom USD 6.42919118 before new
reservations. This guard is an operational choice under standing
credit-funded authorization, not a spending target or verified billing
balance. No repeated approval prompt, no paid fallback; the CLI credit-only
flag records operating mode but cannot itself verify provider billing.
Per-slot meter at most USD 1.50, seven requests. Approved transport
policy continues to a different independent slot after isolated
TRANSPORT_UNCERTAIN, never retries the uncertain request; stop at two
consecutive or three total uncertainties or any other infrastructure,
receipt or cap problem. Durable one-shot marker g411-hard-semantic-started.json.
No modification or reopening of earlier evidence. New source and plan
manifest must match qualification. No execution of untrusted source on host.
Synthetic shared-author single-function tasks remain a limitation;
independent cases/models are still required for confirmation.

Qualification CLI: python -m recourse.semantic_hard_live qualify
--bank-report <exact-report> --g47 <holdout> --g48 <discovery>
--g49 <abandonment> --original <semantic-live> --supplement <semantic-supplement>
--output <fresh-dir>. Review evidence and merge before live run.
