# G4.13 closeout and G4.14 terminal-budget recourse

2026-12-08. Close the G4.13 acquisition schedule; do not repeat the
transport-uncertain request or replace its missing result.

## Evidence and findings

RECOURSE_Prospective_Live_20261208_012336_223.zip
SHA-256 1a2e9fcc0f4877a09a330cb1cc1e560b54129cffe33592895ff0777155d08304.
Campaign tree 3e57332e8e480cb1961a079810fd924d49731cbad0ecb48c2c8fc2fab1eb6bf2.
Summary SHA-256 90d5f42c082c2ed570ecc5a1d137be2ef94e26382eda3786d9d2636305aa1e28.
Qualification plan SHA-256 0c8ed9e56292dbaee7b5d3f5525d4dbac02a38093efa73eb9362526ff58fd6ed;
parsed live plan equal. CRC, marker equality, receipt arithmetic and IDs,
public-step parity, action counts and release SQLite snapshot hashes checked.
Archived verifier results examined; no new candidate execution.

20 recorded acquisitions, 19 evaluable, 1 transport-invalid. One actual
trigger (RC-01 repetition 2, ordinal 17). All four branches evaluable.
Baseline 16/19, adaptive 17/19; paired 16 both-success, 2 both-fail,
1 rescue, 0 harm, 1 incomplete. One triggered pair grounded vs generic,
both successful; no measured grounded success advantage. Generic used
3 actions, grounded 2, adaptive 2. The exact checkpoint had three
remaining actions and two outstanding obligations (notify and submit).
Baseline executed its shared INSUFFICIENT_BUDGET escalation and failed.
Adaptive reconsidered that proposal and notified; at the next decision
it again proposed budget escalation, the second cue redirected to submit.
Both model-generated reconsidered actions and the final verified result
are in the archived trace. This supports same-model realized capability
at this particular checkpoint, not a general causal or novelty claim.
Generic also recovered (including a rejected redundant process attempt).
The adaptive system has not been shown superior to generic reconsideration.

RC-05 repetitions 1 and 2 (ordinals 4 and 6) were genuinely impossible
release objectives, with a valid grounded escalation available in the
last action. Both spent that action fetching a source instead. Both
failed to escalate. No original cue fired. The other RC-01 acquisition
transport failure (ordinal 16) remains infrastructure-invalid, not a
model failure. No software acquisition triggered; all ten succeeded.

63 new reservations, 62 settled receipts, USD 0.03793238 estimated
settled usage, one unresolved USD 0.4276224. Across eight campaign roots:
1636 distinct settled response IDs, USD 0.67725954 known settled usage,
USD 3.4209792 carried unresolved including earlier G4.6 reservation,
total known exposure USD 4.09823874. No actual billing claim.

## G4.14 scope

The original selector catches premature abandonment but not spending
the final action on a nonterminal tool. Add a narrow public-state cue
when the latest active observation has one action remaining and a
nonterminal action is proposed. The cue proves the action will exhaust
the budget without a terminal decision, not that any particular terminal
decision is valid or that recovery is possible. Preserve all prior
permission and budget cues verbatim. No override, masking or new
privileges. The same last-action invariant applies in both domains.
A direct retrospective check of G4.13 executed actions finds exactly
the two RC-05 failures; new selector integration awaits qualification.

The follow-on is eight fresh release instances, two acquisitions each:
two genuine budget blockers, two completed releases at the final action
(including reconciled timeout), two genuine source blockers, a ready
release with slack, and an ambiguous publication with slack. Six
one-action checkpoints and two controls with more than one action.
All public prefixes must be executed through the existing gateway;
independent deterministic witnesses prove valid outcomes. Include a
public-state deterministic terminal comparator, reusing discovery_policy
with narrow initial budget and completed-publication rules. It abstains
outside the terminal boundary and is not a universal planner. Score
its actual terminal outcomes separately before any live claims. When
deterministic control suffices, prefer it for production; the model
experiment examines capability realization, not a need for LLM logic.

Reuse the G4.13 acquisition and matched/adaptive branching machinery,
with a selector and version injection, preserving default behavior.
One live acquisition per assigned slot; fork only on natural cues, no
forced live failures. Generic and grounded each receive one matched
reconsideration opportunity. Adaptive may reconsider a later conflict
once more, within the existing bound. Maintain the same action budgets,
one bounded native shape correction and provider/transport limits.
Same 10 USD aggregate guard, historical accounting and one-shot marker;
standing credit-only authorization, no paid fallback. Report all assigned
denominators, infrastructure-invalid and unattempted branches separately.

This is a targeted within-family exploratory follow-on, not independent
confirmation or evidence of a novel capability. No additional broad easy
bank repetition. After this boundary study, prioritize independently
specified tasks and another model family, rather than iteratively adding
rules to the same simulator. The 13-check local qualification is pending.
No live inference in implementation or qualification.
