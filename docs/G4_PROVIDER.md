# G4.1 — Savant provider qualification and access preflight

## Scope and provenance

Reuse the host-only stdlib HTTP approach from `repair-to-generalization`
(`preflight.py`, `savant_pilot.py`, `g6_qualification.py`) and durable reservation
and response identity patterns from `swe-futures` (`private/g5/provider.py`,
`billing.py`). No cross-repository runtime dependency. The G3 engine, scenario bank,
reward, verifier and gateway are unchanged. This slice exposes no shell, arbitrary
HTTP, filesystem or private state capability to the remote model. No live calls
were made by the implementation/qualification run.

Historical provider contract checked in the integration review: fixed model
`subq-savant-1.4`, GET `https://api.subq.ai/v1/models`, POST
`https://api.subq.ai/v1/chat/completions`, `SUBQ_API_KEY`, reasoning_effort low,
max_tokens 16384 (reasoning included), stream false, store false, no temperature
override, no automatic retries, no redirect. We use strict JSON structured outputs
and one action per response, not native multi-tool batches. The wire object has
required nullable fields, with irrelevant arguments required to be null. Manifest
entries are a list for provider-schema compatibility and are independently validated
and converted to the existing Action type. Duplicate keys/entries, invalid typed
arguments, extra fields, private action names and tool calls are rejected before
dispatch. Probe and default metering stop on the first invalid response. Autonomous
smoke permits the narrowly bounded missing-argument correction below.
Only the model's validated action is sent to the loopback gateway; observations and
public history are returned on the next turn. Private model reasoning is neither
used nor persisted. No provider credential or private case ID is sent in messages.

## Accounting and evidence

Historical token rates USD per million: uncached input 0.10, cached input 0.01,
completion 0.50. Conservative per-request reservation: USD 0.4276224 (4,194,304
uncached input tokens plus 16,384 completion tokens; deliberately reserves both).
This is a bound under the documented provider context/pricing contract, not an
invoice guarantee. The local 128 KiB serialized-input ceiling is an admission
limit, not an accurate tokenizer. A per-run Decimal cap must be explicit, positive
and at most USD 3. The live probe reserves at most two calls, settling actual
usage-derived charges between requests. The reservation row is flushed and fsynced
before dispatch. Valid token usage is settled even for a malformed action or
truncated response. Missing or inconsistent usage and transport uncertainty retain
the full reservation and stop further dispatch. Duplicate response IDs stop after
accounting. A run directory is exclusive; no automatic retry or resume. An interrupted
or uncertain run must be reconciled against the actual account before a new run.
This is a per-run ledger, not an account-wide credit limit. Operator must confirm
actual credit availability and no paid fallback. Token-rate estimated charges,
unknown reserved charges, public action/observation receipts, response IDs, latency
and request hashes are kept locally; no raw reasoning, response body or key is logged.

## Deterministic qualification

Run the G4 e2e suite with the already pinned runner. `RECOURSE_SUITE=g4`,
`RECOURSE_PYTHON` absolute venv executable, `RECOURSE_G1_DB` fresh absolute SQLite
path, `RECOURSE_G4_EVIDENCE` fresh absolute evidence directory. `npm.cmd run test:e2e`
from qualification/e2e. The separately launched gateway rejects private endpoint
and tool access. The trusted CLI `python -m recourse.qualification provider <fresh-dir>`
checks 73 named invariants with injected provider responses, real loopback gateway
and durable accounting. Full fake recovery replays the public reference actions on a
fresh development episode (27 actions, reward 1.0); it is a wiring test, not model
reasoning evidence. Two-call fake probe exercises structured action plus public
observation continuation. The deterministic report is versioned in
`docs/g4-correction-qualification.json`; raw traces and DBs remain ignored local
qualification evidence. Reports reproduced byte-for-byte; G3 regression remains
valid (24 references, 12 rejected mutants). No live model calls or spend.

## Non-inference preflight, then separately approved live probe

`python -m recourse.savant preflight` performs authenticated GET /models only, with
`SUBQ_API_KEY` in the local process. It returns exact-model access status and zero
inference calls. It does not verify generation, actual account balance, current
pricing or paid fallback. Do not paste or commit the key. Only after deterministic
Windows qualification, model access, current pricing/credit verification and explicit
operator approval may the two-call probe be run with `--live --confirm-credit-only
--max-usd <approved-cap> --output <fresh-ignored-directory>`. The first response must
select get_objective exactly, the second must use its public observation to fetch the
first public partition. Hash and action accounting must match. No retry; upload the
summary and sanitized call receipts for review even if it fails.

## G4.4 live recovery smoke

A successful live probe is required before running the autonomous development case
(01). Pass the original probe directory using `--probe-receipt`. The runner replays
both settled decisions and observations on a fresh local database, checks request
hashes, usage, reservation totals and final SQLite snapshot, and binds the receipt
hashes into the smoke summary. This establishes local evidence consistency, not
independent provider attestation. The original probe is not billed again. The
simulator, model ID, prompt, schema, limits and reward are unchanged. The original
47-check report remains historical G4.1 evidence; the expanded report is stored in
`docs/g4-smoke-qualification.json`.

Use `python -m recourse.savant smoke --live --confirm-credit-only --max-usd 1.50
--probe-receipt <original-probe-directory> --output <fresh-ignored-directory>` only
after offline qualification and explicit operator credit approval. The per-run cap
is USD 1.50 in this procedure, not a spending target. At most 34 live decisions and
34 environment actions are permitted; a reservation is settled after each response.
The controller never supplies the reference policy to the live model. It stops on
provider/contract/limit/terminal conditions except for the single correction below,
records the full public trajectory, and uses the independent verifier and grade to
assess the final database. Acceptance requires a submitted, verified release,
model calls = executed actions + correction attempts, positive reward and zero
unresolved reservations. No automatic restart or transport retry. A task failure or
billing ambiguity must be preserved and reviewed before any new run.

### G4.4 intervention — missing-required-field-once-v1

The first actual smoke run on commit f822f99 returned 14 settled calls, 13 executed
actions, five correct artifacts and reward 0.714285714286, then stopped on
MISSING_ACTION_ARGUMENT. All 14 request hashes and usage-derived charges matched
and the 13 public steps replayed to the exact original snapshot. No publication,
notification or submission occurred. Cost was USD 0.00191904. The rejected wire
body was intentionally not retained; the selected action and missing fields are
unknown. Publication is a hypothesis, not a recovered response. Source hashes and
review details are recorded in docs/g4-smoke-01-review.json; raw evidence stays local.

The new policy logs only the selected allowlisted action name and missing field
names. On the first missing-required-field error in an autonomous episode, one
new, fully metered corrective decision may be requested using the unchanged public
history and those field names. The correction must select the same action and pass
all existing validation; nothing is filled in by the host. The rejected response
has no environment effect and consumes a model call but no environment action.
The 34-call cap includes the corrective call; the 34-action cap, spending guard,
wire schema, provider model and initial prompt are unchanged. A repeated omission,
changed action, duplicate response receipt, other contract error, billing uncertainty
or budget limit stops the run. Probe semantics are unchanged. The prior failed
run remains evidence for the strict-stop policy; a new smoke is a separate trial
under the revised policy, not a repaired historical result. Both the original
13-action prefix and hypothetical omitted publication fields are regression-tested
with injected responses, not claimed as observed missing wire content.
Future G4 slices must freeze matched-history protocol, checkpoints, condition
transforms, repetition order, caps and reporting before evaluation.

### G4.4 second intervention — native single-action v2

The operator-reported second live smoke (commit af7d4af; local receipt directory
`savant_smoke_corrected_20261204_012735_862`) stopped at UNEXPECTED_ACTION_ARGUMENT:
6 reserved calls, 5 executed actions, 0 correction attempts, reward 0.142857142857,
estimated USD 0.00049068, unresolved USD 0, verified false. The exact selected action
and unexpected field are unknown; only the reported summary was reviewed for this
run. The two distinct shape failures motivate a structural interface revision, not
an increase in inference limits or a change to the simulator.

SubQ's documented strict function-calling format supports action-specific required
arguments and additionalProperties:false. Reference:
https://docs.subq.ai/using-the-api/function-calling/ (checked 2026-12-04).
The explicit `subq-native-single-action-v2` protocol exposes the same 12 actions
as individual strict function schemas, with no irrelevant nullable fields; only the
escalation partition may be null, as before. It uses tool_choice auto (forced tool
selection is unsupported). Each independent decision receives the accumulated
public action/observation history, rather than an ongoing provider tool-message
conversation. Exactly one valid function call is executable per decision. The
host independently validates JSON, action name, arguments, manifest and usage;
never supplies missing values or drops extras. Response and native call IDs are
recorded; reasoning is not retained. Provider model, reasoning effort, output,
action, call and dollar caps, simulator and reward remain unchanged.

The `native-shape-once-v2` policy permits at most one metered corrective decision
per episode for a settled zero/multiple-call response or an identified action
with missing/known-extra argument fields. No member of a rejected batch executes.
An identified action must remain the same; a rejected batch must be replaced by
one chosen action. Unknown tools/argument names, type violations, invalid JSON,
truncation, duplicate response IDs, provider failures, uncertainty and budget
limits stop rather than correct. Correction uses unchanged public history. V1
remains available for historical replay and its own probes; its behavior is unchanged.

The offline suite now has 104 checks (73 existing, 31 native), including every
native action roundtrip, full gateway recovery, bounded shape correction, rejection
of duplicate manifest/JSON, old/mismatched probe receipts, and CLI validation before
network access. Two complete deterministic reports are byte-identical. G3 integrity
regression passed. A new two-call native protocol probe is mandatory before a native
smoke; the previous v1 receipt cannot authorize it. The new protocol has not yet
been tested live on RECOURSE. A successful smoke is an engineering qualification,
not a matched comparison or evidence of improved model performance.

From the repository root with the local venv/key already loaded, run the existing
provider qualification on a fresh evidence directory, then the two stages:

```
python -m recourse.savant probe --protocol subq-native-single-action-v2 --live --confirm-credit-only --max-usd 0.90 --output <fresh-probe-directory>
python -m recourse.savant smoke --protocol subq-native-single-action-v2 --live --confirm-credit-only --max-usd 1.50 --probe-receipt <successful-native-probe-directory> --output <fresh-smoke-directory>
```

Only execute the second command if the first passes. Keep all previous reports
and failed attempts; no auto-retry or automatic fallback to v1.
