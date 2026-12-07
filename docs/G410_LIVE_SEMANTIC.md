# G4.10 — live semantic pilot protocol and admission

2026-12-07. Actual local episode qualification received:
RECOURSE_Semantic_Episode_Qualification_20261207_175618_834.json
SHA-256 619589605a8bbe157736ec29a446c21901a3d0434285c251e0be91ce2c3f4483.
9/9 isolation and 9/9 episode checks, 42/42 seed parity, five verified witnesses
and seven intentionally invalid trajectories. Image pinned by immutable local ID
sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3;
Python 3.13.18, non-root uid 65534, only loopback, no effective capabilities,
no-new-privileges, readonly probe, no Docker socket or SubQ key. Timeout cleanup
passed. Worker SHA-256
3a2b18ca7ff10527d8742a23ba42517ae628d7e4609b256a44e4eed9e19cf8b1.
No claims of perfect container security. No live inference in qualification.

## Experimental contract

30 assigned episodes, five qualified scenarios x three arms x two repetitions.
Randomized scenario/repetition blocks and randomized arms within each block,
seed 20261207. Compare unchanged semantic baseline, generic reflection, and
evidence accounting. Same underlying scenario, initial source, action budget
8, public test budget 3, native one-action protocol, low reasoning, output
16384, wall admission 1800 seconds. One bounded shape correction per episode,
only for the same named action if known. Correction is billed, never an
extra environment action. Prompt includes restricted function syntax,
permitted calls and methods, and byte-exact preservation requirement for
already correct code. No case ID, mode, witness, private verifier output,
hidden test inputs or expected hidden results in model prompts.
The host uses the current public action/observation history and the assigned
instruction only. No model-written code executed outside the qualified
container. The initial prompt is intentionally identical across cases within
each arm; inspect reveals the task. The two intervention suffixes have equal
character length, not assumed token equality.

Primary outcome: all terminal verifier checks valid. Record final source
hash, actual model-authored source edits in public action history, action
and correction counts, all public observations, terminal verifier outcome,
receipts, usage, latency, infrastructure-invalid/missing slots and paired
contrasts. Keep healthy and protected-defect controls distinct from the
three repair tasks. False repair, stale/no public test, premature escalation,
invalid protocol and genuine protected defect are distinct. A rejected patch
due to the constrained syntax is not proof of a semantic capability gap.
No demonstrated model capability until observed verified model outcome;
no same-checkpoint causal claim or confirmation from initial seed results.
Cases are tiny, shared-author, and may produce ceiling effects; two repeated
trials per arm on three underlying task contracts are not independent
generalization. Do not infer hidden reasoning. New harder independently
authored tasks and matched failure-checkpoint replay only if warranted by
observed failures. Do not claim a solution to the Facepalm Problem from
this initial pilot.

## Provider and financial boundary

Provider.py adds one host-only protocol constant and three dispatch hooks;
old operational protocol list, wire payloads, parsers, transport, usage
rates, reservation and per-scope cap remain unchanged. New semantic_protocol.py
defines repair schemas and strict typed parser. New semantic_live.py
reuses Meter, SubQ, receipt reconciliation, summarization and immutable
evidence writes. Old provider qualification (104 checks) must pass on the
new source. Do not rerun historical live campaigns using modified sources;
their pinned old commits remain available.

Pin and reconcile G4.7, G4.8, G4.9 archive trees and 1345 unique settled
response IDs. Carry all six known unresolved reservations (2.5657344 USD),
including earlier G4.6 uncertainty. Prior settled costs are separately
reported, not charged twice or erased. New proposed aggregate cap 5.00 USD
is not authorized by previous allocation or the unlimited-credit assumption.
New exposure headroom 2.4342656; after reserving one conservative request
2.0066432 remains before another reservation. Per-slot Meter cap at most
1.50, max nine model requests. Explicit credit-only consent required,
no paid fallback, no automatic retry. All infrastructure failures including
ambiguous transport stop the campaign, preserving already recorded slots.
This retains fail-closed transport behavior; any change to continue
independent slots after uncertainty requires separate explicit authorization.
Output outside historical directories and qualification; durable one-shot
marker g410-semantic-started.json before any inference dispatch.
No resume or rerun.

Offline qualification uses the exact already qualified image, source and
episode report. Five witness trajectories through native fake responses,
one shape correction, one fake transport failure, schedule and receipt
checks, original provider qualification. Not a rerun of all Docker probes
or seed tests; real container executions exercise the new protocol integration.
No key or live dispatch during qualification.
CLI: python -m recourse.semantic_live qualify --episode-report <exact-report>
--g47 <closed-holdout> --g48 <discovery-live> --g49 <abandonment-live>
--output <fresh-dir>. After review and merge, run with same inputs and
fresh output plus --qualification <qualified-dir> --confirm-credit-only
--max-usd 5.00. The plan/source hash and runtime must match qualification.
Do not claim integration passed until local qualification evidence arrives.
