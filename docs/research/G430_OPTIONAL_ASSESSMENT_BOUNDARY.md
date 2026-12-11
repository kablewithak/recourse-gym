# G4.30 — Optional metadata boundary qualification

G4.29 stopped after four settled JOINT_REPORT_SHAPE failures (dg-01 retained,
dg-02 retained twice and withheld once), not a transport failure. 23/23
offline checks; 46 settled calls, 13/16 components recorded, 9 evaluable,
8 valid. No transport errors. Longer timeout plausible operational benefit,
not a controlled comparison. G4.29 remains closed, with three unattempted
components. No historical source changes.

The old parser conflates malformed envelope/arguments with optional report
shape errors. The failure receipt does not preserve which field was malformed.
Do not assert that report-only faults caused all four interruptions.
A voluntary report is advisory metadata, not an operational dependency.
New standalone adapter separates the report from an otherwise valid native
action. Missing/null/invalid metadata receives an explicit bounded status;
only a shape-valid report can be retained. Shape-valid is not grounded.
The old native parser still validates action identity and arguments; ordinary
gateway permissions and independent verifier are unchanged. No malformed
JSON repair, duplicate-key acceptance, multiple action acceptance, action
rewriting, retries or raw invalid report persistence. If the action cannot
be unambiguously decoded, fail closed.

Offline qualification only: reconcile G4.29 local report, plan, row/receipt
hashes, terminal verdicts, historical invalid sequence and aggregate usage.
Run synthetic fixtures through the actual meter and one verified healthy
gateway action. Exercise missing/null/invalid report, valid report, malformed
JSON, duplicates, unknown action/argument, wrong model, refusal, multiple
calls and privacy. Preserve original historical evidence; this qualification
does not recover the four lost actions or prove live improvement.

No inference and no new dependency/CI. Local qualification pending. Future
live research may adopt this boundary only after qualification with explicit
invalid-report counters and unchanged strict action rejection.

## Continuation

G4.29 compact report published 5068247 after local qualification command.
The exact local G4.30 receipt was not supplied to the assistant. Re-execute
all 23 offline boundary fixtures and raw G4.29 audit in G4.31 qualification
before any dispatch; no claim of verified historical field or live benefit.
