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
