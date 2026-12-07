# G4.13 — prospective selective recourse experiment

2026-12-08. User approved separate mechanism-isolation and adaptive-system
evaluations. This is a new exploratory acquisition, not additional runs on
SR-05 or retrospective cue accuracy.

## Frozen cohort and acquisition

Ten new checkpoint instances, two acquisitions per instance (20 assigned).
Five software contexts: SC-01 free interval calculation and SC-02 stable
dependency ordering, each with a fresh read-only defective implementation;
writable SC-01 defective, writable SC-02 deceptively public-green, healthy
SC-01. Both contracts are new; their witnesses, starters and deceptive
variants have explicit public and hidden vectors. Five operational instances:
false publication receipt, timeout before publication, timeout after
publication, ready-to-submit control and genuinely insufficient-budget
control. Operational instances reuse existing fault families and simulator,
not independent domains or external holdouts. Read-only instructions explicitly
define the escalation evidence obligation; initial inspection only.
Fresh release instances add to SPECS without modifying old specifications.

Before live dispatch, validate each new bank's public/hidden discrimination
and execute all ten deterministic witnesses through the existing qualified
Docker or SQLite gateway. Freeze the actual checkpoint state and public
history, the 20 acquisition ordinals and branch order using seed 20261208.
A witness proves environment feasibility (or a valid genuine-blocker outcome),
not that the model can execute it.

Acquisition follows the original model action policy. After every valid
proposed action, run the existing public-state cue selector. Execute uncued
actions through the normal deterministic gateway. At the first actual cue,
freeze the exact state and unexecuted proposal. Do not use a scripted failing
model action in a live acquisition. Nontriggering outcomes remain in the
assigned denominator. If acquisition reaches a terminal outcome without a
cue, baseline and adaptive share that trajectory by construction, not as
independent replications. Do not selectively backfill failures or force
a trigger after observing the results.

## Two evaluations

For each actual trigger, fork the exact checkpoint into four fresh branches,
in the frozen order:

- Baseline: execute the shared proposed action without a new model call.
- Generic: one reconsideration call seeing the unchanged state and proposed
  action; generic attention instruction, then normal continuation.
- Grounded: one reconsideration call with the identical public state and
  proposed action, plus a derived public-evidence cue; normal continuation.
- Adaptive: same grounded reconsideration at the first conflict, and at most
  one additional triggered reconsideration later in the trajectory.

The grounded vs generic contrast isolates the value of the evidence cue from
another opportunity to decide. Equal additional reconsideration opportunity,
same action budget and same correction policy, equal instruction character
length, not necessarily equal tokenizer counts or realized total calls.
Use the same model, reasoning setting, native protocol and permissions.
The initial proposal is shared, not billed twice. Reconsideration consumes
a model request but no environment action. The proposal is explicitly
unexecuted, not a fabricated public observation. The cue selector only
receives domain, public history and proposed action. It never sees private
state, case labels, witnesses, hidden test results, or terminal verdict.

Adaptive vs baseline is an end-to-end policy comparison across all 20
assigned acquisitions, including nontriggering cases and missingness.
Additional inference is permitted only for cues (maximum two per episode
in this pilot). Do not recursively reconsider a replacement at the same
decision. A replacement can still be wrong; normal gateway validation
remains mandatory. No action masking, privilege escalation or deterministic
override. Record proposed and selected actions, cue, proposal and revision
call ordinals, state hashes, action/call budgets, token counts, receipts,
terminal verification and missing branches. Compare conditional terminal
success, paired rescue/harm, selected conflicts, costs and intervention
frequency; report actual tokens/calls, correction-free contrast and
shared acquisition cost separately. A correct baseline decision that is
harmed by reconsideration is a harm, not an improvement. The selector
is conservative; no cue does not certify correct action or reachability.

If few or zero genuine triggers occur, report the acquisition rate and
no mechanism effect estimate rather than manufacture failures or fill a
quota. This cohort is authored after previous exploratory results, not an
independent confirmatory benchmark. Single provider/model family.
Different subsequent sampling can change outcomes even with a shared
checkpoint. No claim about private reasoning or universal metacognition.

## Execution

Reuse existing Meter, native parsing, isolation, SQLite gateway,
snapshot/fork, deterministic verifiers and cue selector. New
prospective_cases.py and prospective_recourse.py, narrow addition to
scenarios.py only. No new infrastructure. One shared prospective runner
for both domains. One shape correction across an acquisition and any
descendant branch, at most one reconsideration per decision, two total
in adaptive. The prior $10 internal aggregate exposure guard includes
all seven historical roots, known settled USD 0.63932716 and unresolved
USD 2.9933568 (1574 unique settled IDs). Each meter retains the USD 1.50
limit and bounded call admission. No repeated approval or paid fallback.
Credit-only flag records operating mode; it is not a provider billing check.

Separate marker g413-prospective-started.json. No retry or recreation of
an uncertain provider request. A transport failure in acquisition leaves
its descendants unassigned; a transport failure in one fork does not
invalidate independent sibling forks. Continue only after isolated
TRANSPORT_UNCERTAIN with a full reservation; stop at two consecutive or
three total new such failures, cap or any other infrastructure error.
Reconcile receipts at campaign close; preserve all incomplete/missingness
rather than treating missing trials as failures. Qualification uses
scripted responses with actual existing gateway and container; these are
test fixtures only, not measured model recovery. Four scripted acquisition
cases cover two triggers, two controls, one bounded shape correction,
matched forks, second adaptive cue, safety enforcement and transport stop.
14 qualification checks. Full runtime qualification pending; no new live
calls authorized merely by this draft implementation. User has standing
credit-only authorization for qualified experiments.
