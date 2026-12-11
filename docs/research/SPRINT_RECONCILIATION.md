# Sprint reconciliation — RECOURSE | 11 December 2026

**Status:** independent research instrument built and qualified within the
documented tool boundary; research sprint ready for disciplined closeout, not
a completed scientific result. G4.32 executed, compact report publication
pending. This is an addendum, not an amendment, to the original 12-page
Recourse.docx, *RECOURSE / Product Requirements V1.0*, 26 November 2026.
PRD remains untouched; it is in the project Library, not tracked in this repo.
The original byte copy was unavailable for export during this handover; the
original document text was read directly. No reconstructed PRD is substituted.

## 1. Original commitment versus observed delivery

| PRD requirement (p. 3) | Status | Evidence / remaining condition |
|---|---|---|
| PR1 synthetic data release, controlled faults, observable tools | Implemented and qualified in original scope | [G1](../G1.md), [G2](../G2.md): five partitions, typed gateway, 24 curated cases / eight families. Freeze this environment. |
| PR2 deterministic faults, checkpoint/fork and same budget | Qualified locally in defined boundary | G2/G3; G4.16 12/12 external parity after seed control. No new adapter or storage layer needed. |
| PR3 independent reward, preservation/integrity/termination | Qualified core | [G3](../G3.md), [report](../g3-qualification.json): named mutants rejected, 24 reference outcomes, deterministic reward. Distinguish partial reward from valid terminal. No arbitrary-code sandbox claim; G3 report's Windows e2e status pending is not silently promoted. |
| PR4 bank and observable baselines, paired research and auditability | Bank/baselines established; research partial | G4.5–32 evidence; original bank holdout now exposed. No robust history impairment/recognition/recovery effect across families. |
| PR5 portable competition adapter, lean local qualification, R0 spend | Partial / competition deliverable out of scope | G1 explicitly records independent research, no HackerRank submission. External AgentDojo adapter qualification is not official competition acceptance. Pinned local tooling and credit-only controls exist; no new paid service; estimated usage and unresolved reservations are not billing proof. |

PRD p. 10 required one fixture bank, one runner and one mutation manifest,
not a generalized framework. By the pre-handover checkout, the recursive
tree has 25 Python files under qualification/e2e/ (including extractors and
adapters, not 25 independent experimental runners). This is a signal of
accumulated engineering complexity, not a productivity metric. PRD p. 11
proposed 30–45 engineering hours and USD 25 of competition credits subject
to approval; actual hours unknown, original proposed credits are not an
authorization. No retrospective rubric score or competition rank claimed.

## 2. Original build gates (PRD pp. 10–12)

| Gate | Reconciled position |
|---|---|
| G0 | Model-free local e2e reference/mutant fixture and pinned runner documented; competition eligibility not established and no longer the project scope. |
| G1 | Core vertical slice built; synthetic operations, reconciliation and independent verification. |
| G2 | 24-case bank, 21 valid releases / 3 grounded escalations reference contract, no-op rejection, 11 contrasts; split was frozen. Later evaluation exposed original holdout families. |
| G3 | Core integrity/reward qualification, 12 critical mutants killed in checked-in report; tool-only boundary not an arbitrary execution sandbox. Retain exact reported Windows e2e status; do not rerun whole suite to improve documentation. |
| G4 | Substantial exploratory results; flagship causal explanation remains unestablished. Close with transparent limitations. See findings and next plan. |
| G5 | Official competition adapter/submission/ownership/rank not established; independent research report and reproducibility bundle are the relevant remaining delivery. Do not restart competition work without a new operator scope decision. |

## 3. Original scientific questions and current programme

Original PRD p. 2 and p. 8 ask a narrower history-induced impairment question.
The unchanged current north star broadens the question to demonstrated versus
realised capability. Do not confuse the PRD's numbering with the expanded
programme's numbering, or assume history is the mechanism.

| Original PRD question | Current interpretation / status |
|---|---|
| RQ1: failed execution history causally reduces subsequent success | Current RQ1 existence + RQ2 mechanism; G4.6/7 exploratory retention contrast concentrated in XR-02, not a general causal history effect. |
| RQ2: separate useful evidence from unsupported assumptions | Current RQ2/3; calibrated reports sometimes grounded, sometimes wrong; grounded reports can coexist with bad actions. |
| RQ3: choose recovery, preserve progress | Current RQ4; verified recovery under interventions and standalone successes observed, no robust autonomous improvement. |
| RQ4: recognise when intervention helps versus disrupts | Current RQ3/4; G4.31 all declines, two harmful generic revisions, no rescues. |
| RQ5: targeted recovery versus more inference, controlled resources | Current RQ4 and resource analysis; G4.13 generic also rescued, G4.14 deterministic control superior as an engineering choice for that class; no robust resource-controlled advantage. Current programme adds RQ5 independent generalisation, outstanding. |

PRD minimum A/B (original failed history vs equivalent neutral history) and
recovery-choice comparison were partially investigated. Exact original
matched-history manipulation and minimum balanced beneficial/harmful/neutral
coverage should not be declared universally satisfied: G4.6/7 operational
assessment retention is narrower, and subsequent studies change other
conditions. Preserve known negative/incomplete results; prioritize one
causal contrast only if existing evidence warrants it. Stretch C/D/E/F,
additional models, training integration and broad deployment claims are
deferred. No model weights/training improvement claim.

## 4. Latest sprint: evidence and cost

| Item | Standard | Semi-formal |
|---|---:|---:|
| Assigned/recorded | 8/8 | 8/8 |
| Evaluable / verified valid | 7 / 6 | 7 / 6 |
| Initial strict grounding (assigned) | 5/8 | 5/8 |
| Correct immediate forecasts (shape-valid forecasts) | 43/66 | 41/57 |
| Initial grounded + correct forecast + valid terminal | 2 | 1 |
| Invalid metadata step counts | 5 | 3 |
| Invalid typed action trajectories | 1 | 1 |

G4.32: 27 offline checks passed; 132 calls reserved; estimated USD 0.13236550;
zero new unresolved, no transport errors reported. Two invalids ordinals
4/6 (INVALID_TYPED_ACTION). Targets dg-02 and dg-03 each 2/2 both arms;
blocked dg-04 2/2 both; tight-budget dg-08 0/1 both, one invalid in each.
No semi-formal-only target success, no dg-02 joint+valid in semi-formal,
control pairs incomplete. Preregistered screen failed. Equal observed
terminal counts do not establish equivalence or zero true effect. Forecast
accuracy is conditional on treatment-dependent valid reports and histories;
a correctly forecast rejection is not recovery. No new experiment here.

Source: operator console supplied 11 Dec (verbatim values transcribed in
[G4.32 closeout](G432_SEMI_FORMAL_REASONING.md)); report
docs/research/evidence/g432/semi_formal.json not yet committed as of source
checkout dc9ca8e15ea4c806e481f57eb334dd8305fa4f60. All G4.23–31 published
reports (excluding engineering-only G4.30) remain independently identified
in PUBLISHED_REPORTS.json. Latest G4.31 exposure USD 7.72735090; adding
G4.32 reported usage gives provisional USD 7.85971640 (1.01775800 estimated
settled, 6.84195840 carried unresolved, not known actual billing). Confirm
G4.32 receipts and unique IDs before final registration.

## 5. Scientific closeout versus product/commercial delivery

The buyer segments in PRD p. 3 are prospective, not validated demand.
Existing verifiable proof assets support an engineering audit of agent
recovery (failed-vs-valid continuations, unnecessary actions, preservation,
unsafe attempts and actual usage). They do not support an ROI claim,
production SLA, frontier-lab adoption, training advantage or universal
recovery controller. A future commercial pilot must use a separate
customer-specific dataset and acceptance criteria. Do not spend this
research sprint building a productized deployment.

## 6. Remaining deliverables

1. Publish G4.32 and finish evidence ledger once; no repeat run.
2. Synthesize representative verified same-checkpoint contrasts and define
   one identifiable candidate mechanism with an effect worth pursuing.
3. One decisive matched test, only if an audit establishes eligibility and
   future credit authorization; otherwise close the mechanism as unidentifiable.
4. Conditional autonomous recovery test only if a credible gap and mechanism
   survive; independent generalisation only to support a general claim.
5. One research report: question, method, fixed denominators, effect estimates
   and uncertainty, positive/negative/invalid outcomes, limitations and
   reproducibility pointers. Close with honest bounded conclusions even if
   the broader north star remains open.

See NEXT_RESEARCH_PLAN.md for hard stopping and scope rules. No new live
experiment is authorized by this addendum.
