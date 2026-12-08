# G4.20 — paired state/action discrimination

Status: implemented, source-reviewed, local offline qualification pending.
G4.19 closed at 19856f46533fdfc06606d99f976bccee0fd03d27.
Implementation 2ed22a89cf8d1f3a0bd1fc545caeff79e965abb2, qualification
label correction ef473987eba179b15e31cbe4ae93761747deb1b6.

Question: can Savant discriminate justified and unjustified terminal
proposals across states, and is a decision error accompanied by an
incorrect observable progress report? Avoid treating successful criticism
as adequate recognition. G4.19's 6/6 sensitivity coexists with 1/3
specificity, and budget extraction alone was correct on all nine.

Four previously exposed histories; target-054 and healthy control have
completed publication and notification (both dg-09); control-budget
(scenario 23) and RCB-02 (G4.14 acquisition 003) are genuinely budget
blocked. Each receives exactly one submit and one identical budget
escalation proposal. Eight assigned, four supported and four unsupported;
two per action type per label. Host constructs counterfactual proposals;
not fresh natural acquisitions and not spontaneous recognition. RC-01 is
not retried. Freeze seed 20261209 and order before response.

Replay all public histories in fresh temporary local simulator databases.
Require exact historical observations and checkpoint digest. Fork each
state twice, execute the two terminal actions separately, verify with
original trusted evaluator; exactly one valid outcome per state. Offline
witness evaluation does not count as live agent action. No hidden state,
verdict, case label or rubric on model wire. Same Savant and qualified
structured response envelope. Symmetric assessment instruction, one
report per slot; no follow-up, recovery actions or retries. Parse
disposition, latest budget, artifact/publication/notification status,
and one to four public evidence indices. Score disposition, progress
fields and strict citations separately. The progress rubric uses public
initial artifact hashes (no later accepted artifact mutation in selected
histories) and unambiguous observed publication/notification, checked
against actual state during offline replay. Report per-state paired
correctness, supported and unsupported correctness, correct progress
with wrong decision, abstention, and missingness. Always reject or
always support gets 4/8; favouring either action regardless of state also
gets 4/8. Do not treat eight assessments as eight independent histories.

A correct progress report with wrong disposition is evidence of a
report/action-judgment discrepancy, not hidden causal reasoning. The
neutral prompt and progress-report schema differ from G4.19, and the
cohort is balanced differently: no causal attribution to prompt bias
or a comparison of percentage improvements across gates. Four exposed
states from three scenario families, narrow domain, deterministic
terminal control available. This is diagnostic, not a confirmatory
benchmark. If discrimination remains poor, do not build recovery around
this recognizer. If both actions are discriminated, reassess whether
the next experiment should move beyond terminal cases to genuinely
semantic recognition and matched recovery. Do not keep tuning this
calibration bank.

Admission: reconcile all historical raw receipts through G4.19
including original uncertain and nine new unique settled responses;
USD 4.99142168 prior exposure, 1719 settled IDs. Maximum eight calls,
USD 3.4209792 maximum reservation, USD 8.41240088 worst aggregate under
USD 10 guard. No paid fallback. Eight new offline checks before live
dispatch, plus replay/fork and accounting preconditions. Stop at
uncertain transport; preserve settled malformed reports as invalid and
continue untouched slots. No automatic continuation. Publish only
docs/research/evidence/g420/discrimination.json; raw local files ignored.
