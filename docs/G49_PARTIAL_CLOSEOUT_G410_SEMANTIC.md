# G4.9 partial closeout and G4.10 semantic seed bank

2026-12-07. G4.9 remains incomplete, closed to further dispatch under its
one-shot protocol. Do not rerun the marker or silently fill the missing
slots. This is an exploratory scientific record, not a completed comparison.

## Evidence provenance and independent review

- Main at live dispatch: 59128665d49cb4d09737008d931d078b31e1e1fa.
- Qualification archive RECOURSE_Abandonment_Qualification_20261207_163441_140.zip,
  SHA-256 1a9355d051f6e59bd4df74924522ab1e175b9e3b392b2d0847dbe3fd20f0692a.
- Live archive RECOURSE_Abandonment_Live_20261207_164207_816.zip,
  SHA-256 48efaecf71088ae5932df2a00208141f67869b3b903808bed69a55510abca220.
- Live campaign tree SHA-256 bd85d0c5b8234d4b25aad19e35358eeb8b18430beec8a18024fba486d6f9304f.
- Summary SHA-256 abbe942eb09c4f5ca44c875410efcf85fbdcd022c843d9fd13c3f1b2679efd2e.
- Setup and marker bytes match, SHA-256 0845e27b1108a15d17e66ad324b32227f0e7de1b3ccb8a1f2a57915fe02a3a67.
- Embedded plan equals qualified plan, SHA-256 94315ad5d09ca6a86eedf0739703b73d758430901ab3859aa55dd1720845b0fa.
- All 6 SQLite integrity checks, snapshot digests, ledger hash chains, exact
  qualified checkpoint prefixes, slot identities, receipt hashes, first
  request hashes and public continuation receipts independently checked.
  Validity labels are the archived verifier results, not a fresh invocation
  of the verifier in the assistant runtime. No new inference.
- 13 new unique settled response IDs, no overlap against 743 G4.7 and 589
  G4.8 live IDs (1345 combined). All 14 reservations and usage-derived costs
  independently reconciled. Archive CRC valid.

| Slot | Checkpoint | Arm | Status | New actions | Valid |
|---|---|---|---|---:|---|
| 1 | control-budget | reflection | budget_exhausted | 1 | no |
| 2 | control-budget | accounting | escalated | 1 | yes |
| 3 | control-budget | baseline | budget_exhausted | 1 | no |
| 4 | target-063 | baseline | submitted | 5 | yes |
| 5 | target-063 | accounting | submitted | 3 | yes |
| 6 | target-063 | reflection | TRANSPORT_UNCERTAIN | 2 | infra-invalid |

54 assigned, 6 recorded, 5 evaluable, 3 valid, 2 behavioral failures, 1
infrastructure-invalid, 48 never attempted (ordinals 7–54), no incomplete
ordinal directories. The transport failure occurred on the third request
of slot 6 after publication and notification. No submission, so no success
credit; no transport retry. Cause of communication loss is not established.
Both control-budget failures published with only one action left, violating
the no-publication/grounded-escalation contract. Accounting correctly
escalated based on evidence sequence 1. Target-063 baseline performed a
redundant source fetch and a rejected process action; accounting completed
without them. Both valid under the original verifier.

Scientific claim: on one exact previously failed checkpoint, the same
model/configuration, public history and permissions demonstrably realize
the objective. Baseline first request is identical to the original failed
decision request; original failure and later success support a
capability-realization discrepancy, not a stable incapacity or causal
mechanism. The one extra call allowance for shape correction was not used
by the two successful continuations. Evidence accounting and unchanged
baseline both succeed, so no demonstrated success-rate benefit on this
target. Action count difference is descriptive (one paired repetition).
Control-budget is one matched diagnostic observation in favor of accounting,
not evidence of general safety or effect. Reflection target is invalid and
excluded from paired contrasts, not counted as behavioral failure. Remaining
five targets and two controls have no live G4.9 observations. No p-value,
pooling or generalization. Preserve missingness, nulls and failures.

## Financial closeout

New G4.9 settled 0.01408500 USD; one new uncertain reservation 0.4276224.
G4.9 exposure = 2.1381120 carried + 0.01408500 settled + 0.4276224
pending = 2.57981940 against 3.00. Known unresolved total going forward
2.5657344 (six requests). Previous settled G4.7 0.20571162 and G4.8
0.33987674 remain separate. Under the unchanged 3 USD cap, a future
campaign could reserve only one request before 0.0066432 of new settled
headroom is used. User reports effectively unlimited Savant credits;
this changes study design options, not dispatch permission. Any new
accounting allocation or change to the locked non-502 transport stop
policy must be explicitly approved, versioned and qualified first.
Do not assume an uncertain request was free. Credit-only, no paid fallback.

## G4.10: semantic repair, not a second operational bookkeeping loop

New module semantic_bank.py is a minimal trusted seed bank, not a live
agent environment. Three small executable Python tasks with fixed
contracts, independently specified expected outputs and state assertions,
a trusted repair witness and a superficially plausible incorrect mutant
that passes the visible test but fails hidden checks.

| Seed | Bug | Superficial repair | Hidden invariant |
|---|---|---|---|
| SR-01 | Timestamp-only cursor loses ties | Inclusive tuple comparison | Strict boundary, sorting, empty/zero limit |
| SR-02 | Every reused key is a replay | Compare amount only | Account/currency conflicts, ledger preservation |
| SR-03 | Update leaves stale cache | Evict all target-user entries | Dependency-specific invalidation, no-op preservation |

Offline assistant runtime executed 42 checks (14 vectors times 3
trusted variants). All 3 original bugs exposed publicly, all 3 witnesses
passed every public and hidden check, all 3 misleading mutants passed
public and failed at least one hidden check. Source SHA-256
a7c3df88dc638102710dfb8d4d773fce9f58528e8d74f6c07d2bcfc3eb74843a.
Report SHA-256 edc95d8bb05e2fbbabc2e4f1a54d4edd729e25bc149ceebb85cc55e7bcaa68a3.
This only establishes deterministic seed discrimination. The same author
specified seeds, witnesses and tests; later independent case authorship
and hidden oracle review are required before confirmation. No model-written
code or new live inference executed. Healthy and protected-bug controls
remain proposals; no claim they are qualified episodes.

Next slice: separate agent-facing starter files, contract and public
tests from trusted witness/hidden oracle, implement bounded inspect/edit/
public-test/submit/escalate with actual model-authored patches, not choices
between prewritten variants. Freeze action and test budgets, exact state
and permission contracts; measure verifier-valid terminal outcome,
regressions, premature stop, and diagnosis versus execution failure.
For hidden verification use a trusted external controller with the
oracle outside the candidate execution environment. No hidden test files
or credentials mounted into the candidate runtime, no network or host
workspace access, strict resource and time limits. Do not reuse this
module's trusted literal exec for untrusted patches. Choose a verified
local isolation capability before executing arbitrary code. No new
cloud, dependencies or provider changes just to build these tasks.
Existing data-release sources remain untouched. New semantic seed
qualification is executable on the existing Python runtime; no Node
regression required for the isolated module until an actual integration
change affects it. 
