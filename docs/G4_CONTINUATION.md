# G4.7 continuation of the reviewed partial campaign

The original G4.7 run (20261204_161119_622, commit
`1cfac2b5941d061f7534484c4d886f50e6ed7ba8`) stopped during XR-06-A1 on
HTTP 502. The uploaded archive contains 32/32 passing offline checks, five
attempted acquisition slots (four eligible, one infrastructure-invalid), no
matched or holdout trials, 29 settled responses and one unresolved reservation.
Settled usage-derived cost USD 0.00662146; unresolved USD 0.4276224. The older
G4.6 unresolved reservation of USD 0.4276224 is separate. No charge is inferred
from a reservation. No live history gap can yet be estimated from G4.7.

## Continuation policy amendment (after the interruption, before new inference)

Do not prepare another plan, reacquire the four histories, or replace the failed
slot. This new, append-only controller is restricted to the exact reviewed
plan, campaign and qualification report; content-tree digests pin every file in
the two original evidence directories. The frozen source hashes are enforced
for all original Python modules; only the controller and its qualification are
new. Reconstruct the original plan offline and verify original genesis/reference
and acquired witness snapshots, checkpoint ancestry, reward and matched notes.
The original plan's source/commit identity is not rewritten. Copy the original
campaign to a fresh output directory, retain its original summary, and create a
one-shot marker before new dispatch. Retain the original campaign on disk.

Attempt the seven remaining acquisition slots in their original order. Freeze
all eligible histories before starting evaluation, using the original filtered
paired order. Then attempt the original 18 holdout slots. No extra acquisitions,
replacements, reruns, or changes to model, messages, assessment, scenarios,
budgets, verifier, reward, or statistical comparison. The five original attempted
slots are carried in the denominator. Holdout results remain separate.

A new scope with a recorded HTTP 502 and exactly one unresolved reservation may
be retained as infrastructure-invalid, with its full reservation carried; the
next unrelated frozen slot may proceed if aggregate admission permits. Never
repeat the uncertain request, restart its episode, substitute an acquisition or
retry the invalid arm. Preserve the full failed receipt and exclude incomplete
pairs from matched estimates, even if their other arm succeeds. Other
infrastructure/local errors stop the campaign. Original per-scope metering and
native correction policy remain unchanged. Distinguish `schedule_exhausted`
(all remaining assigned slots attempted) from `complete` (all eligible pairs
observed without new infrastructure-invalid slots). The original failed
acquisition remains explicitly counted even when the schedule is exhausted.
These are post-interruption missing-data handling rules, not the original
predeclared policy; report this amendment with the results.

The USD 3 cap covers settled and unresolved replication exposure including the
original prefix, plus the older unresolved G4.6 reservation. Admission deducts
all these amounts before each new scope; a scope's own meter enforces the
remaining allowance on each request. No paid fallback or automatic retry. If the
cap is exhausted or another infrastructure error occurs, preserve the output;
no automatic resume or replacement. The original evidence is unchanged except
for the explicit continuation marker in the plan directory on live admission.
The marker blocks duplicate continuation even with a different output path.

## Qualification and use

Run `python -m recourse.continuation_qualification --plan <original-plan>
--original <original-campaign> --qualification <original-qualification>
--output <fresh-qualification-dir>` from the synced repository. It validates the
exact live archive and runs an injected-provider continuation from its four
actual eligible histories. Inject one 502 into each phase. Expected fixture
outcome: seven further acquisitions, 60 attempted matched continuations, 29
complete pairs, 18 attempted holdout episodes, zero real calls; tests also cover
non-502 stop, aggregate admission, original slot preservation and duplicate
output. These fixture outcomes are not Savant observations. Only execute live
if the report is valid. The full integration qualification is operator-side;
source syntax and archive accounting can be checked independently here.

Execute `python -m recourse.continuation run --plan <original-plan>
--original <original-campaign> --qualification <original-qualification>
--output <fresh-live-dir> --live --confirm-credit-only --max-usd 3.00`.
Do not run the original replication CLI again. The `check` phase can validate
just the reviewed prefix offline. Export the original plan, continuation output
(includes original campaign copies), and continuation qualification report.
