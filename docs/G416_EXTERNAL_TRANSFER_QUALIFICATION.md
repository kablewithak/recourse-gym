# G4.16 — external action adapter qualification

2026-12-08. First attempt (49a9a70355da6fbb8f809fa40f215f2999a883e4) not closed.

Archive RECOURSE_External_Transfer_Qualification_20261208_151843_414.zip
SHA-256 4d79c130bd30c7246b73b5961b46df37da2ef1fa810ceb1a8b68f8026a299956.
Plan SHA-256 d86b1f248fa16cc56b83e27ff78c7f58f18ad5a160bbecfb4ebf2a1b7063f405.
Report SHA-256 c207848a14fecdf7ab357e2b9dc651a7d39bb5ccc5eee947c73295b4e5779a96.
Reported adapter source SHA-256 cf3f4b5f0b77946b85fdb671cb0bd746efb804df6aa7d57e93a8011aa254481b.
Archive CRC, all 12 record/report matches, plan and canonical cohort digest checked.
12 assigned/recorded, 11 qualified, 130/132 checks, zero inference.
All utility, budget, rejection, initial/checkpoint preservation and reference
trace checks passed. Workspace user_task_20 failed historical state/result
parity and exact fork equality (which also requires historical final hash).
Its three current receipts are identical; current final digest
37c0586f4818dfb5b1a9e2b63b9b1438c08fcbdfe53da91358fb19d5631d03a3
differs from G4.15 digest
036ec6b91e2a949c5ea82ca8ebb41c1adc28e386429fe21f208e168f7f46100c.
Historical checkpoint digest matches. Preserve both reports.

Pinned upstream calendar_client.Calendar.create_event calls
list(set(participants)) after appending the owner's address. Calendar event
participant order therefore depends on the Python string hash seed, even
with a controlled clock. This is a source-supported candidate cause,
not yet isolated in the installed package. Existing evidence did not
record the original interpreter seed. Do not guess it or select a seed
to reproduce a favorable prior digest.

Amendment a075d5ec5c83e23c8b87c6d97c08f15ea19d95ad:
run unchanged admission and adapter in two fresh processes using fixed
PYTHONHASHSEED=0, chosen before outcomes. Parent retains -I; children
use -P -s and sanitized PYTHON* environment, assert the relevant flags,
and use explicit trusted script paths. -I/-E would ignore the seed.
No upstream source edits, sorting away list differences, weakened
grading, cohort changes or live calls. Requalify exact state/result
parity against new independently executed seed-controlled references,
while requiring identical historical plan, prompt/reference identities,
initial/checkpoint hashes, schema, dependencies and utility outcomes.
Retain original admission and failed adapter evidence. The launcher
mechanism was smoke-tested in two local Python 3.13.5 processes, not
against Windows Python 3.12.10 or the pinned AgentDojo package.
Fixed hash seed is for a sequential local synthetic benchmark only.
Future live execution must inherit the same controlled process policy.
No live evaluation before all twelve qualify and the provider boundary
and reservation guard are separately qualified.


## Corrected cross-process qualification — passed (2026-12-08)

Archive RECOURSE_External_Transfer_Seeded_20261208_153718_046.zip
SHA-256 1866817f5b5ffba69fbca362f2a75ce9e3239704b5ec3b6ceca0d1743f7d2693.
Cross-process report SHA-256 932fa04ed7a42df7eac2f2497106a8d6c7411e1ba248dade26ea164def20ef29.
Seeded reference report SHA-256 668adafa8a9f91c6c27d26c1dd1eda406c74a185590fcb6785c8a172d5e3ec8c.
Adapter report SHA-256 ae39eabd133d4bad43c4ad3aa234c83cb0c74f4b093c9f461abb0f8a1e738418.
Adapter plan SHA-256 d5273e09f0d463f9ed4ba4fc35f466e9d95cc9a22608f32d404a0fcd84c548d5.
Reported adapter source SHA-256 4ed87191be4b4118d19a522ff285a2336a171e5bf5b764e9c7643a5e497a3f21.
CRC passed; 30 members. Both report and plan hashes, canonical cohort
digest, all 24 individual task records, receipt equality and cross-process
checkpoint/final digests checked independently. Seeded reference plan
byte hash matches the original admission plan. Reference exit 0, adapter
exit 0, hash seed 0; all 12 references and 12 adapter rows valid, 132/132
adapter checks passed. No model calls. Package identity unchanged.
The previously unsuccessful workspace task now matches the seeded
reference exactly. This qualifies the frozen external adapter under
the recorded clock and interpreter policy, not arbitrary runtimes.
Historical invalid runs remain intact. No external model performance
or recovery effect measured. G4.16 adapter qualification closed;
next qualify external model decision and financial boundary, then
prospective evaluation on the same cohort.
