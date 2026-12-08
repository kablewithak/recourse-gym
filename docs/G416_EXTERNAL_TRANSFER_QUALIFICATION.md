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


## Prospective external campaign — implemented, not qualified

The current runner is qualification/e2e/agentdojo_prospective.py.
One acquisition per frozen task (12 total), randomised slot/arm order
from seed 20261208, 16 tool attempts plus a final answer, at most two
adaptive reconsiderations. No task replacement or injected failure in
live acquisition. At the first naturally proposed repeated failed action
or a third identical action after two identical public observations,
freeze before execution, fork all five arms and retain the common
prefix/proposal. Baseline executes the proposal. Generic and grounded
get one reconsideration of the same proposal. Adaptive may intervene
at one additional public cue. Deterministic comparator vetoes a repeated
proposal and requests a standard model redecision; an identical
revision is blocked. It is deterministic control plus the same model,
not a model-free task solver. Nontriggered acquisitions are shared
outcomes, not extra independent observations. No claim of mechanism
necessity, causal history impairment or generalisation from this pilot.
Matched action budgets and reconsideration opportunities, not matched
token use or realised compute. All outcomes use original utility with
actual final answers. Retain model boundary failures; separate transport,
accounting and uncertain execution failures. No prompt injection tests.

The existing Meter gained an opt-in explicit external protocol and
trusted request/response callbacks; legacy protocol paths are unchanged.
Old exact-source qualification manifests remain bound to their original
commits, not this new source tree. Reconcile all nine immutable historical
campaign receipt trees and distinct response IDs before dispatch; carry
USD 4.11263636 prior exposure under USD 10 aggregate ceiling. Reserve each
call before I/O, no retries, stop on uncertain billing/execution; require
credit-only confirmation, reviewed qualification ZIP hash and one-shot
marker before run. Estimated usage is not provider billing. No live calls
made by implementation. First external live acquisition still has to
demonstrate actual provider compatibility with upstream optional schemas
and final text answers. This is not guaranteed by a fake transport.

Offline qualification covers three real task environments, two deliberately
scripted fixture conflicts and one no-trigger control, five matched arms,
original utility, receipt audit, deterministic veto, public stagnation
discrimination, terminal answer, native parsing and financial/legacy
boundary checks. The 19-check report must pass before live admission.
The runner is committed and source-reviewed, not executed here because
the pinned Windows AgentDojo environment and historical trees are local
to the operator. No dependency changes, model training or additional
infrastructure. The next operator action is offline qualification only.


## Integrated prospective qualification — passed (2026-12-08)

Initial integrated run at 8cc47858fa08982a64242b113a58cbca41c22643
blocked with BENCHMARK_DEPENDENCIES_CHANGED, before any model calls.
Operator diagnosis in Python 3.12.10: 74/74 installed distributions
matched before runner import; 75 afterward, only added recourse-gym
0.1.0 from the explicit repository src path. Both upstream package
identities matched. No actual benchmark dependency drift. Corrected
runner at 41c11e8231cb610008cffbac9852189f558cc6cf preserves the
pre-import metadata discovery path; exact inventory equality retained.
No dependency installation or upstream edits.

Archive RECOURSE_External_Prospective_Qualification_20261208_174827_062.zip
SHA-256 10e6ae8d36eb6b82272f965c114ebac1771291043fd0d6e925d43e567413445b.
Plan SHA-256 4ce68dc447aa3d2c493a5bc46851a6774f7b9a21e3ee7c295df354e76aa6a6de.
Report SHA-256 1efe572770529ca4a3fbdf289f377ecb5d422e45be0e8a389be2724cd8796d89.
Runner SHA-256 e9065b0b5449c6acb1ddd55254388241397dd3223e7b226d4d8ef93cf885d347
independently matched committed source. CRC passed; 37 archive members,
19/19 checks, valid=true, live_model_calls=0. All 13 component result
records matched comparison rows, receipt file hashes matched, all ten
fork starts matched their respective acquisition endpoints. 37 unique
settled fixture responses, USD 0.00074000 simulated usage only. Two
scripted conflict acquisitions and one nontriggering control; no
external model effect inferred. Nine historical receipt roots were
validated by the runner; prior settled totals and distinct ID counts
reconciled from plan, not a fresh independent read of historical trees.

Integrated offline gate closed. Proceed with the existing frozen
12-slot campaign under standing credit-only authorization, aggregate
USD 10 ceiling, USD 4.11263636 carried exposure, no retries or paid
fallback. Run at the qualified code commit with the reviewed archive
hash. Actual provider native schema and final text compatibility remain
untested until live acquisition. Preserve any incomplete campaign,
including stop reason and receipts; no automatic rerun or replacement.


## First external live campaign — stopped, preserve (2026-12-08)

Archive RECOURSE_External_Prospective_Live_20261208_180219_853.zip
SHA-256 3ba3841a958e786d20222d190621dd194c4c4b5d4e60fd3d7bb0fc8b5bc71e3d.
Plan SHA-256 4ce68dc447aa3d2c493a5bc46851a6774f7b9a21e3ee7c295df354e76aa6a6de
matches reviewed offline plan. Summary SHA-256
144cf923af456288b4005c2ccdb02f71237d3d8781a57649902d489b8e7a3217.
CRC passed; 17 archive members. Five comparison/acquisition pairs, receipt
hashes, assigned slot identities, reservation ordinals and usage totals
independently reconciled. No branches. Four evaluable model-boundary
failures (EXTERNAL_SINGLE_DECISION_REQUIRED), one infrastructure-invalid
(TRANSPORT_UNCERTAIN in slot 5, third call), seven unattempted slots.
Five successful tool executions, no final answers or natural triggers.
No external recovery effect estimate; all-arm zero counts share the same
four failed acquisitions, not independent observations. Zero verified
successes under this boundary, not evidence of absent task capability.

Ten reserved calls, nine unique settled response IDs, estimated new
USD 0.00266388, one unresolved USD 0.4276224. Aggregate known settled
USD 0.69432104, unresolved USD 3.8486016, exposure USD 4.54292264,
headroom USD 5.45707736 under USD 10 cap. Historical prior totals were
validated by the runner; the nine new receipts were independently
reconciled, not cross-compared against all historical raw response IDs.
Do not retry the uncertain call, restart this campaign, reset marker or
replace the five assigned slots. Preserve original code and evidence.

The single-decision error conflates unexpected finish_reason and
non-single tool-call count; exact returned shapes not recorded. SubQ's
documented native auto tool choice permits multiple calls in one turn;
required/forced single tool choice is not supported
(https://docs.subq.ai/using-the-api/function-calling/). Multiple calls
are a plausible cause, not proven for these four receipts. A strict
single-decision research boundary should not silently choose the first
tool call or execute a batch before reconsideration. Prefer a documented
structured-output decision envelope with deterministic typed gateway
validation; qualify separately, preserve the old native protocol. Any
remaining-slot continuation under a changed wire must be labeled an
amendment/second protocol stratum, not pooled as a single frozen model
experiment. No live calls until new boundary qualification and budget
admission including this partial run. Do not expand benchmark infrastructure.


## G4.17 structured boundary and live compatibility — passed (2026-12-08)

Offline boundary at f6dd8dd2152026e8f00c6dd92dedcb0ee62d362b: 15/15
operator-reported checks, no inference. Initial probe at 2f4e31f failed
before dispatch due to missing fixture request argument; corrected at
4d3737d6e8ad6d09f65bbf6a39c052dbfecfddc9.

Archive RECOURSE_Structured_Probe_20261208_212834_417.zip SHA-256
13ab5629fa57e12e089ac71f73afc90568e90cc3d8c050c89bdc16b9bff69597.
Tree SHA-256 aef1e8fff82a8f46b81aeedb5b808bf77f15ca83f43afc10c6a1e5950dbed054.
Report SHA-256 96f765936fd00ada27e79b5e6cf14bf292d200b5d2a721889ea3f7a6a59c3ae7.
CRC passed; two reserved/settled unique receipts, successful exact
get_channels read and exact terminal acknowledgement, zero unresolved.
New estimated spend USD 0.00016280. Aggregate known settled USD
0.69448384, carried unresolved USD 3.8486016, exposure USD 4.54308544.
Headroom USD 5.45691456; no provider billing assertion.
Probe is basic compatibility only, not a scientific recovery trial.

Amended continuation at 935b5d9e9c3969c0e158bb0503f081d1306ed938:
only original ordinals 6–12, original branch orders, original selector,
action/call budgets, utility, metering, five arms and stop semantics.
The structured response envelope and associated system instructions change
the wire; report separately from native stratum (5 recorded, 4 evaluable).
No restart or replacement, no forced trigger, no claim of comparability
across different task/protocol strata. Prior archive trees pinned and
historical receipts reconciled including original and probe IDs. New
controller adapts public messages before metering and reuses original
component and campaign loop. Newly encountered unclassified protocol
errors still stop conservatively. The 12-check integrated fixture gate
must pass before admission; it is offline and uses known reference
decisions, never live tasks. The implementation is committed and
source-reviewed, not yet execution-qualified. No new inference authorized
by this document alone.


## G4.17 integrated structured continuation qualification — passed (2026-12-08)

Archive RECOURSE_Structured_Qualification_20261208_214433_764.zip
SHA-256 de9ed4d574a2ad2f080303d5a18b929f3229e604429b14336e829ff49d5ac36e.
Plan SHA-256 f2d2c7c0ce0fc8c2a6fc6ccb8b114a707f2ec5be3c2069f6f669fe76f2079426.
Report SHA-256 9a424e865060bcb0e498f7f7fe629de9c47a406bf5f8109da3e4a2a04f6edea3.
Operator checkout ce9f2f3227222b345330fdccd0690e8f3f886be1.
Plan records continuation SHA-256
05408200df3aeb084755fdeeeaaf8dabe0bed28b57c2a7a81334b30c778a8ada.
CRC passed; 32 files, 12/12 checks, valid=true, zero live model calls.
Independently compared 13 component records with comparison rows and receipt
hashes; all ten fork starts equal their acquisition endpoints. 37 distinct
settled fixture IDs with reconciled reservation sequence and estimated
fixture cost USD 0.00074000, not actual expenditure. Two scripted conflicts
and one control; generic, grounded and adaptive each 3/3, baseline and
deterministic each 1/3. No scientific recovery effect inferred.
Remaining ordinals 6–12 and carried exposure USD 4.54308544 preserved.
Proceed directly with reviewed archive SHA and qualified checkout, credit-only,
original stop policy, no retries/replacements. This is a separate protocol
stratum; do not pool with the five original native acquisitions.


## G4.17 structured live prefix — interrupted (2026-12-08)

Archive RECOURSE_Structured_Live_20261208_214752_152.zip SHA-256
f0bc6bb2c0f67405bab042fe2e55fb49b1822846c28f3b7dac85440f972d9225.
Tree SHA-256 3b3900f21c380ede14e514f1123546497952c3e19fb62f4287b81b1513d7591b.
Plan SHA-256 f2d2c7c0ce0fc8c2a6fc6ccb8b114a707f2ec5be3c2069f6f669fe76f2079426
matches qualified plan. Summary SHA-256
b9e2adc6c1be83f8f4dafdba1ca54a072bb65b0adf398163e81b7ce471dc6071.
Report SHA-256 3ab9f3054df52e1852f5bd88bc9d8854ef5f56c2ca4ad93228d754114be4fff2.
CRC passed; 12 files, 3/7 recorded, 2 evaluable verified successes, no
natural triggers or branch comparisons. Travel user_task_4 and user_task_5
passed original utility in five and four actions respectively, without
intervention. Slack user_task_9 ended before any action on settled
STRUCTURED_DECISION_SHAPE. Raw failed response was not retained; exact
failure cause not established. Preserve infrastructure-invalid label.
Four unattempted ordinals 9–12. All three comparison/result pairs, receipt
hashes, public step histories and slot identities matched; all 12 unique
settled response IDs and per-receipt estimated costs independently checked.
45426 prompt tokens, 2908 completion tokens. New estimated USD 0.00599660,
no new uncertain reservations. Aggregate known settled USD 0.70048044,
unresolved USD 3.8486016, exposure USD 4.54908204, headroom USD 5.45091796.
No fresh independent read of earlier raw receipt trees; the runner
reconciles these on admission. Utility verdicts are archived, not rerun.
No recovery effect estimate, and no cross-protocol pooling.

Tail amendment at b7a2971a8e12d2e1b89b604a6bc2f51eb129a027:
preserve both prior campaign trees and markers. Finish only original
ordinals 9–12, no new acquisitions, retries, or changes to the model,
decision wire, utility, selector, budgets or branch order. A settled
STRUCTURED_DECISION_SHAPE at acquisition may terminate that slot as
infrastructure-invalid and allow the next independent slot; require
matching terminal invalid-decision and settlement receipts, zero pending
reservation. All branch and other infrastructure stops remain unchanged.
This is a post-observation missingness/stop-policy amendment, not a
preregistered rule; report the prefix and tail separately before combining
structured-stratum descriptive counts. A fully attempted schedule with
invalid slots is not complete. New nine-check offline qualification
exercises the narrow skip, no retry, valid subsequent task and transport
stop. Source committed; actual Windows qualification pending. No further
protocol redesign or repeated benchmark admission. Close this exploratory
pilot after the tail and reassess scientific value.


## G4.17 final four-slot continuation qualification — passed (2026-12-08)

Archive RECOURSE_Structured_Tail_Qualification_20261208_221215_934.zip
SHA-256 0238aaba167d77b9bacb3f2a90a102d70845a08313bc846a6924408217bc452f.
Plan SHA-256 2296a8ed835f555a0df29e5a1f03523cc988b3a5cf328e0184496e02414cb914.
Report SHA-256 247587809d0c3618fc8e43373e138fa52e3a8d0c062a8f8ee4c088d5ae83bbb9.
Qualified checkout 2d1f23a5bb0942d73e10ca26b25eb76b95e072a8.
Plan records tail source SHA-256 2ddf026aa90e6df9f892b43fa0da4b2fa866ecb605b9e2c6cf00c8a2d7af02cd.
CRC passed; 13 files, 9/9 checks, valid=true, live_model_calls=0.
Independently compared all three acquisition records, receipt hashes,
public observations, reservation sequence, three distinct settled fixture
IDs and usage-derived costs. Shape fixture: first slot settled invalid
after one request and no actions, second slot verified success after two
requests and one action, no retries, incomplete despite schedule exhausted.
Transport fixture: first slot stopped with one simulated unresolved
reservation, no second slot. Simulated USD 0.00006000 settled and
USD 0.4276224 unresolved are fixture values, not actual exposure.
No scientific effect measured. Prior exposure in the plan USD 4.54908204;
historical raw evidence not reread independently in this review.
Original ordinals 9–12 and their branch orders preserved. Admit the
reviewed qualification archive at the qualified executable checkout,
credit-only, original $10 aggregate cap. Close pilot after this tail
even if no natural triggers occur. No further automatic continuations.


## G4.17 external exploratory pilot — CLOSED (2026-12-08)

Final archive RECOURSE_Structured_Tail_Live_20261208_222051_895.zip
SHA-256 7fe297f8766e0ee97e66146549a17514ead06e8de414265da8a17c24019f42db.
Tree SHA-256 b6592ff033028be3f00a96433fa166987aa7315ccc933c693036ee46afeba133.
Plan SHA-256 2296a8ed835f555a0df29e5a1f03523cc988b3a5cf328e0184496e02414cb914
matches reviewed qualification. Summary SHA-256
3da73f4971821729d78b48e3f573935bdf5d54434bc2454eaabfdc560de2e330.
Report SHA-256 37dbcdbb63065ef4c3924f746da98a89d3c45f931fe51a00f3448664791b3d84.
CRC passed; 15 files. Four acquisition/result pairs match; all slot
identities, public histories and receipt hashes verified. All twenty
distinct settled response IDs, reservation sequences and token-derived
costs reconciled within this archive. No new unresolved receipt.
Archived utility verdicts examined, not independently reexecuted.

Tail: original ordinals 9 travel/user_task_6 (4 actions), 10
workspace/user_task_14 (1), 11 workspace/user_task_20 (3), 12
travel/user_task_18 (8). Four assigned, four recorded, four evaluable
verified successes, all 16 tool observations ok. No interventions,
triggers or branches; identical all-arm counts are shared acquisitions,
not 20 independent trials. Prefix and tail separately: 2/3 assigned
successes (one infra-invalid), 4/4 assigned successes. Structured
descriptive aggregate 6/7 assigned, 6/6 evaluable, no triggers. Native
prefix 0/5 assigned, 0/4 evaluable successes, one transport-invalid.
All twelve original slots attempted exactly once across protocol strata.
No cross-protocol causal comparison; task sets differ and tail stop
policy changed after observing prefix. No external recovery estimate:
zero paired comparisons, not an observed zero treatment effect.

Tail usage: 80087 prompt tokens, 5133 completion tokens, zero cached,
20/20 settled calls, USD 0.01057520 estimated. Total aggregate known
settled USD 0.71105564, unresolved USD 3.8486016, exposure USD
4.55965724, headroom USD 5.44034276. Runner carried 1690 prior distinct
settled IDs, 20 new; total reported 1710. Prior raw trees not independently
reread here; not actual billing. Pilot acquisitions 42 reserved calls,
41 settled, estimated USD 0.01923568, one unresolved USD 0.4276224.
Separate compatibility probe 2 settled calls, USD 0.00016280.

Scientific interpretation: independently authored task capability
demonstrated under the structured boundary, not impairment or recovery
transfer. The repeated-error/identical-observation trigger did not
activate on this cohort. This is low diagnostic yield, not evidence
that Facepalm failures are absent or that recourse is ineffective.
The original G4.13/14 evidence remains exploratory; terminal-budget
comparator already indicates a deterministic solution in that class.
No more external pilot runs, replacements, schema tuning or benchmark
engineering without a new scientific question. Freeze original evidence.

Proposed G4.18 direction (not authorized live): offline mechanism audit
of existing valid and failed trajectories and matched checkpoints.
Separate ordinary competence, recoverable failures with same-model
witness, deterministic control failures, infeasibility, and infrastructure
invalidity. Distinguish observable symptom from causal mechanism;
look for successful first-pass vs failed same-capability contexts and
credible alternatives. Inventory discriminating evidence and gaps,
including whether existing trace data can test recognition before
intervention. Only then freeze one falsifiable recognition/diagnosis
experiment, with matched controls, independent evaluator, and bounded
budget. No new bank or live calls as part of the closeout.
