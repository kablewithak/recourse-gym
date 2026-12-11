# Evidence workflow

The registry contains 23 historical sources from G4.5–G4.17, recovered from prior research context and the checked-in closeouts. Seven are required for the current G4.18 audit. Exact known archive hashes are admission requirements; G4.6 uses a historical pattern with a pinned digest because the exact basename is not verified. Missing optional sources are recorded. Do not rename a new ZIP to make it appear to match an old one.

`qualification/e2e/research_evidence.py` is a standard-library-only, read-only source extractor. It checks archive SHA-256 and CRC, binds the expected live root (or reviewed plan/summary hash), keeps qualification fixtures out of live records, verifies recorded receipt hashes and comparison/result equality where present, and writes a new snapshot through a temporary directory. Original files are untouched. It reads no credentials, calls no provider and runs no candidate or historical model. It never extracts ZIP members into the repository. Run `python -I qualification/e2e/research_evidence.py --self-test` before export. No installation needed.

Generated files: `evidence/g418/index.json` gives source status, counts and links; each campaign `index.json` contains projected summary, schedule where present, and record locations with output hashes. Individual records include archive/source-member hashes, structured public histories or continuations, proposals, verifications, usage/receipt projections and checkpoint identities where present. Comparison records are broken into actual acquisition/branch components, not duplicated as independent observations. Witness records are separately marked `archived_witness_not_model_trial`. Compatibility probe is not a task trial. Catalog-only sources are integrity-verified, not projected or executed.

## Registry immutability

`EVIDENCE_REGISTRY.json` is the byte-pinned historical archive catalog used by G4.19 and downstream qualification. Its SHA-256 must remain `e92368defb1c3b4e0ebd5f7758a7feac8ed4b8d94c481db9e58cd378ff1e637f`. Do not modify it in place, even to append metadata. Record compact published reports in `PUBLISHED_REPORTS.json`; retain original paths, commit IDs and hashes. Future archive catalog extensions require a separately versioned file and explicit consumer qualification. The G4.24 pre-dispatch REGISTRY_CHANGED failure on 2026-12-10 was caused by appending publication metadata to this catalog, not by a changed archive entry. Original blob restored; historical runner checks unchanged.

## Publication and limitations

Only the allowlisted fields and finite labels/identifiers are retained. Unstructured source code, requirements, prompts, arbitrary tool content, private reasoning, and unknown values are omitted or replaced by SHA-256 references; unknown keys are dropped except approved structured maps, whose unknown keys are aliased. Hashes are not an anonymisation guarantee. All sources are synthetic research archives; review projected files and staged paths before any push, and keep the repo private. Never force-add ignored evidence or raw ZIP/SQLite/JSONL files.

Projection is intentionally lossy, not a byte-identical replay. Missing fields remain missing. For G4.8 and G4.9 `public_continuation` may omit the trusted initial prefix; use the G4.9 witness records and exact checkpoint identities to join where applicable. Prior experiment scores/feasibility labels are archived results, not new verifier invocations. Receipt projections are not new provider billing assertions. Use checked-in source/closeout documents when exact prompt wording is material; if the redaction prevents a necessary inference, do not invent it. Request only the smallest extra safe structured field from the operator. No raw evidence uploads to chat for routine work.

Tests performed before bootstrap publication: built-in self-test (redaction, deterministic projection, fixture exclusion, immutable output, tamper rejection); actual mounted external archives (12 acquisition records, 4 projected sources including the probe, 3 catalog-only qualification archives; 7 core historical archives unavailable in this runtime). Full local historical integration remains unverified until operator runs it. Any malformed or changed archive blocks publication rather than silently exporting a different study. Do not delete a prior snapshot to run again; choose a fresh snapshot name when a new versioned registry is explicitly admitted.

For new chats: start with `CURRENT_STATE.md`; retrieve only the active mechanism index and relevant campaign/record paths. Keep closeouts immutable. After functional evidence extraction, inspect `git status`, stage only the new research docs and extractor, review the diff, commit semantically, then push the existing research branch without force. Update `CURRENT_STATE.md` when a gate changes. Do not merge research or rerun a live campaign just to publish evidence.

## Closeout amendment (2026-12-11)

CURRENT_STATE.md, RESEARCH_RETROSPECTIVE.md and NEXT_RESEARCH_PLAN.md now
control active work. Original evidence and old runner qualification rules
remain intact. For a new analysis, use the existing qualified snapshots,
registered commit/digest and scoped receipt checks; do not recursively
replay all historical archives unless a specific material mismatch requires
it. Verify new-run receipts, outcomes, hashes and provenance. G4.32 report
pending publication, do not register until actual digest/commit verified.
No new export or source change just to conduct this handover.
