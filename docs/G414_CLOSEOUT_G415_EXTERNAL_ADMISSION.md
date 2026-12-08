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
