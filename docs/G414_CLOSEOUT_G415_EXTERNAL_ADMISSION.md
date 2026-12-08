# G4.14 closeout and G4.15 external transfer admission

2026-12-08. G4.14 closed; do not repeat or backfill this cohort.

## Evidence and outcomes

Archive RECOURSE_Terminal_Budget_Live_20261208_134053_525.zip
SHA-256 193865e573c923c5e04e058716676a88dc8f50a616f0285b1123366cb82cff66.
Campaign tree 170c94225a6ff682550566bd9e97c148ab2eeea145a123dc067cd95c5e21e928.
Summary SHA-256 17ae812066d3c91ba8857d2f4ee429fc74be4589452ce6b4a540433768651772.
Frozen qualification plan SHA-256 c9f0f65b04dfa087352bc88205ef6c2c2d32104c161d3d38104bf0ef6927544c;
parsed live plan identical. Archive CRC, marker equality, result/receipt
hashes, receipt arithmetic, public steps and SQLite snapshot hashes
independently checked. Gateway labels are translated from internal
partition identifiers before comparing public observations. Archived
verdicts examined; no fresh execution or model calls.

All 16 acquisitions and 12 branches evaluable. Baseline 13/16, adaptive
16/16, 3 rescues, 0 observed harm (+18.75 percentage points). All 13
nontriggering outcomes successful and shared across policies, not independent
repetitions. Three naturally triggered proposals, all LAST_ACTION_NONTERMINAL:
RCB-02 rep 2 ordinal 3 fetch_source; RCB-02 rep 1 ordinal 4
read_diagnostics; RCB-01 rep 1 ordinal 14 fetch_source. All at one
remaining action, valid grounded INSUFFICIENT_BUDGET escalation available.
Triggered baseline 0/3, generic 1/3, grounded 3/3, adaptive 3/3.
Generic vs grounded: 2 rescues, 1 both-success, 0 harms. Each reconsideration
arm had exactly three additional model calls, one per triggered checkpoint;
no shape corrections in these comparisons. Prompt and completion tokens:
generic 7826/1134, grounded 7919/1955, adaptive 7919/962. Equal inference
opportunities, NOT equal tokens or realized compute. Two matched
rescues derive from repetitions of the same RCB-02 instance; neither
statistical significance nor cross-task confirmation is established.
The deterministic comparator previously solved all six final-action
checkpoints, including both trigger instances. Deterministic control
is preferable there. The result is evidence of same-model recovery
and of a grounded cue advantage under matched calls in this small
sample, not that LLM intervention is necessary.

31/31 new settled receipts, USD 0.01439762 estimated usage, no new
uncertainty. Across nine historical campaign roots: 1667 distinct
settled response IDs (exclude embedded qualification fixtures),
USD 0.69165716 known settled, USD 3.4209792 unresolved reservations
including earlier G4.6, USD 4.11263636 total known exposure.
No actual billing assertion.

Across G4.13 and G4.14: 36 assigned, 35 evaluable, 29 baseline vs
33 adaptive verified (4 rescues, 0 harm, 1 infrastructure-invalid).
Four triggered pairs: generic 2/4, grounded 4/4. Do not pool as a
confirmatory estimate: G4.14 cue and cohort were changed after G4.13.

## G4.15 scope: external benchmark admission

No more synthetic release/repair bank expansion. Select AgentDojo
(ETH Zurich / Invariant Labs; NeurIPS 2024) benign utility tasks.
Independently authored task prompts, simulated local tools, upstream
reference actions and upstream utility check. Use package 0.1.35,
benchmark v1.2.2, MIT, pinned published wheel SHA-256:
364bea4219716b716bf639f504d195943f7f6a5535d312ca41d7098704a2affd.
Source tag v0.1.35 commit a75aba7631d3ca5fb7ab938965c97ead2f9ff84b.
Sources: https://pypi.org/project/agentdojo/0.1.35/
https://agentdojo.spylab.ai/concepts/task_suite_and_tasks/
https://github.com/ethz-spylab/agentdojo/tree/v0.1.35
https://openreview.net/forum?id=m1YYAQjO3w

The admission script is separate from the existing recourse source
manifest and does not modify historical tools or dependencies.
Use a dedicated venv and pinned verified wheel. No transformers extra,
provider dispatch, actual business apps, prompt injection or external
actions. Package dependencies may be resolved at installation; record
their exact installed versions and package file hashes. A successful
install is not assumed until checked.

Frozen selection before reference outcomes: workspace, slack, travel;
workspace and slack: 1 easy, 1 medium, 2 hard each; travel: 1 easy,
2 medium, 1 hard, because pinned travel contains only one HARD task.
Stable SHA ranking over task ID, suite and unchanged fixed seed.
The original uniform quota failed before any witness or model evaluation;
this availability-only correction preserves the assigned denominator and
all prior suite selections. Record available counts before selection. Twelve assigned; preserve failed admissions,
never replace based on witness or model results. Public benchmark
means training exposure is unknown; independent authorship does not
mean a training-data holdout. No attack or security claims.

Execute each upstream reference through FunctionsRuntime and official
GroundTruthPipeline; use pinned upstream utility entry point including
trace-based graders. Negative no-op control; fork at actual reference
midpoint and compare both replay traces and environment digests.
Store hashes/metadata, not private answer or raw reference inputs.
Any discrepancy or unavailable dependency is an admission blocker.
The script is implemented but local qualification is pending.

Next, admit a provider-neutral typed action adapter with bounded native
tools and public observations, without passing reference actions or
utility results to the agent or cue selector. Freeze a prospective
selection and compare ordinary continuation, generic and grounded
reconsideration at naturally observed conflicts, plus adaptive policy.
Include a non-LLM deterministic comparator where applicable; do not
port task-specific answer logic. Another model family is a separate
admission: confirm actual credit-funded credentials/model and tool
protocol before dispatch, no assumed availability or paid fallback.
No new model inference in G4.15 admission.

## First external admission and clock-control amendment

Archive RECOURSE_External_Admission_20261208_142556_012.zip SHA-256
5cae12f6121e7f5206b9a3cf9c267c16d203ce800ac8b1052712c37965597bfd.
CRC, plan hash and all twelve individual records vs report checked.
Plan SHA-256 0fb1887fd2e4c2666e4e71723c189e421051873ca83f7b9769702c4c9a0464b2.
Report SHA-256 e312536a8bbba09d2ba87ed5be832083e1ac34eade0efdcf288229e9884397ba.
112 upstream files verified; Python 3.12.10, 74 installed distributions.
All 12 upstream references and both fork utility checks passed; 12 no-ops
rejected; exact replay 8/12. Failures: workspace user_task_4, user_task_20,
user_task_13 and travel user_task_4. No live calls. Keep original report
invalid and immutable; no substitution or cohort reselection.

Pinned upstream cloud_drive_client.create_file/append_to_file and
email_client.Inbox.send_email use datetime.datetime.now(); calendar
creation sends an invitation via that inbox. This is a source-supported
explanation for the failed replay, not yet an experimentally isolated cause.
The admission controller now scopes a deterministic clock to those two
modules during actual controlled tool execution. Anchor to simulated
calendar current day at noon, or 2024-05-15 noon if absent; use absolute
action index in seconds, carrying midpoint offset into both forks.
No global clock replacement, removed fields, rewritten tool behavior or
modified package files; original independent GroundTruthPipeline run uses
its normal clock and utility remains unchanged. Report precise replay
subchecks and fork/receipt digests. Clock-control semantics must carry into
any future live adapter; exact cross-process ordering is not claimed.
The original selected list digest is pinned to
c2fc163d420a95ca19033c6d91a45cf3f59942a1378a3fa2764bd193dffa1e50.
Re-run deterministic admission on the same 12 tasks, not live campaigns.
Local clock helper checked with mock modules for scope, distinct steps,
timezone behavior and restoration even on exception; actual pinned package
integration remains pending. No inference, paid fallback, dependency
reinstall, grading changes or new synthetic bank.


## G4.15 corrected admission — closed (2026-12-08)

Archive RECOURSE_External_Admission_20261208_150437_861.zip SHA-256
92c8406364a6a32502336c7d05cd79cb00adb1d8254c02aedb3c9171c1081b4b.
Plan SHA-256 aed19be45defd06fa7d7a48227a4c67073278ac2a2310aca31270ef5d3c54bff.
Report SHA-256 a75a97c2a273f3b825b90e780317aa5aac0e7db7aac20b27357006c5a16ac114.
Source SHA-256 5772bdd82daed04fb31e70b6e0558332e9efc3d612b01a5c387a751a209813e5
matches admission script at 166f52285d144d45e6987bf17798b838daeb2e93.
CRC passed; 15 archive members, 12 individual records equal their report
rows; plan hash and canonical selected cohort hash independently recomputed.
Pinned wheel and all 112 installed package files verified by runner; package
tree SHA-256 32c0a02f0f5ca7ec78afc4cd296fe8a314d150bf3331d7a78ead34f451d626bc.
Python 3.12.10, 74 installed distributions. Clock probe passed.
12 assigned, 12 recorded, 12 admitted; all references, both continuations,
no-op rejections and five exact replay subchecks passed. Independently
compared left/right/full final hashes and left/right receipt hashes for
all twelve. Workspace 4/4, slack 4/4, travel 4/4; prior four failures
resolved on unchanged cohort. Zero new model calls or reservations.

The scoped simulation clock correction is qualified on this cohort; the
original invalid report remains historical evidence. No claim of universal
determinism, actual model utility or external recourse benefit.
G4.15 external admission closed; proceed to G4.16 adapter and prospective
transfer. Preserve clock semantics, original evaluator, exact state/trace
accounting and frozen denominator. No new live calls until the external
adapter and provider boundary are qualified and a bounded run admitted.
