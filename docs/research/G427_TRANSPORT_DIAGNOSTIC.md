# G4.27 — Transport diagnostic (engineering, not a scientific result)

2026-12-11. G4.25 and G4.26 were stopped by communication uncertainty;
G4.24 was a settled shape rejection, not a transport failure. Distinguish
these categories. No repeat or continuation of closed behavioural campaigns.
Resolve avoidable observation loss before further RQ2/RQ3 research.

## Evidence and intervention

Current SubQ transport maps URLError, TimeoutError and OSError to
TRANSPORT_UNCERTAIN and records only the generic code. Uncertain receipts
lack duration and underlying reason; settled latency cannot establish the
cause of lost responses. G4.26 audit verifies raw results/receipt hashes,
checkpoint and certificate digests/verdicts where applicable, plan identity,
historical accounting (1770 unique settled IDs) and summarizes 15 settled
latencies. Two uncertain ordinals 16/17 lack causal diagnostics. Do not infer
provider outage or charge from a reservation.

Standalone transport_diagnostic.py uses the existing SubQ opener injection
seam and NoRedirect, without changing old source or replay hashes. Retain
fixed wire, endpoints, model, TLS verification, and 10s GET/90s POST
urllib socket timeout (not a total wall-clock deadline). Classify DNS,
TLS, socket timeout, connection errors, HTTP status and protocol/body
failures from exception type, not raw message text. Distinguish open
phase (may include connect, send and header wait) from body read or close.
Capture monotonic elapsed and header elapsed milliseconds. No secrets,
headers, URLs, raw exception messages, request bodies or response bodies
in transport metadata. Previously unhandled HTTPException subclasses
are converted to safe OSError so the existing meter records uncertainty.
No retry, no timeout increase, no transport/provider substitution.

## Bounded qualification

Offline: fixture classification for open/read timeout, DNS, TLS, reset,
remote disconnect, incomplete body, HTTP 502; settled native success,
model listing, privacy. Recompute before any live inference. Retain all
existing historical records and verify current source hashes.

Live: one model-list GET preflight, then four newly defined distinct
native diagnostic requests from deterministic public prefixes of dg-02,
dg-03, dg-05 and dg-06, each with a transport sample instruction. No
environment actions are executed; these are not new research trials or
replacements of uncertain requests. The payloads are not a statistically
representative workload sample. One independently metered call/slot,
USD 1 cap/component, full unresolved reservation retained; stop on two
consecutive or three total transport uncertainties, immediately on other
errors. No paid fallback, temporary credit-only authorization, no aggregate
ceiling during authorized week. No GitHub Actions. One-shot marker.
Compact transport.json, raw receipts local only. Console prints compact
qualification and timing/classification results, not full plan.

## Decision

If timeouts reproduce near the configured limit, test an explicitly
predeclared longer socket timeout on new diagnostic slots only if warranted;
if DNS/TLS/reset/HTTP errors occur, investigate that path instead. If no
failure reproduces, report unresolved root cause, keep instrumentation for
subsequent real research and do not repeat health probes. Four successful
canaries cannot prove provider reliability. G4.27 qualifies observability,
not a reliability improvement. Next research still targets the Facepalm
Problem, not provider benchmarking. Source-reviewed, local qualification
pending.

## Closeout — 2026-12-11

11/11 offline checks passed, 1770 historical IDs reconciled, four fresh native
canaries all settled/evaluable, no failure reproduced. POST elapsed 7.485,
36.000, 11.187, 9.844 s; catalog GET 1.156 s. Historical G4.26 successful
latencies min/median/max 8.343/23.140/81.016 s; three >=60 s. The two old
uncertainties lack timing and underlying causes. No timeout or reliability
improvement claim. No further health-probe campaign. Preserve the injected
observer in G4.28 and original timeout/no-retry contract. USD 0.00184182
new estimated settled, zero new unresolved, cumulative USD 6.31948646,
1774 settled IDs. Published 2a2e369. Local raw G4.27 receipt replay is
required by G4.28 before dispatch.
