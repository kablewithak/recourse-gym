# RECOURSE — current research checkpoint

Updated 2026-12-09. Read this file first in a new conversation. Follow the links only when relevant; do not load the entire evidence tree.

## Objective

See [NORTH_STAR.md](NORTH_STAR.md). The Facepalm Problem is the gap between demonstrated and realised capability. Historical interference is one candidate, not the thesis. The gym and recourse controller are instruments.

## State and evidence

- G4.13: 16/19 baseline vs 17/19 adaptive; one natural matched rescue, no observed harm. Generic also recovered. One transport-invalid acquisition.
- G4.14: 13/16 baseline vs 16/16 adaptive; three natural matched rescues, no harm. Deterministic comparator solved all six final-action checkpoints. Prefer deterministic control for that class.
- G4.15–17 external pilot: closed. Twelve assigned and attempted once; native 0/4 evaluable, one infrastructure-invalid; structured 6/6 evaluable, one infrastructure-invalid. Zero triggers and zero recovery comparisons. No causal comparison across protocols. No new benchmark engineering.
- G4.18: targeted audit closed. [Trace audit](G418_TRACE_AUDIT.md), evidence checkout 7b9d5b71b38c39ed38e577006277740b7cd97999. All seven core archives present; 306 projected records including witnesses. Six unjustified budget stops have feasible witnesses; target-063 unchanged replay and RC-01 recovery establish conditional model capability. Premature abandonment is the lead phenomenon, not an established mechanism. Recognition calibration now closed (G4.19).
- G4.19: closed; 9/10 evaluable, 6/6 target labels correct, 1/3 controls preserved, 4/9 strictly grounded. All nine budget counts correct. RC-01 transport-invalid. Do not deploy this recognizer as a recovery gate.
- G4.20: closed, 8/8 requested state fields fully correct, 6/8 dispositions correct, 5/8 strict grounding, 2/4 complete pairs. Two abstentions on valid budget escalations; no wrong non-abstaining dispositions. No causal comparison to G4.19. Prefer deterministic terminal control; no more terminal calibration.
- Finance: USD 0.72146228 estimated settled, USD 4.27622400 unresolved, USD 4.99768628 exposure, USD 5.00231372 headroom. G4.21 maximum ten requests, worst aggregate USD 9.27391028. Credit-only, no paid fallback or uncertain retries.

## Active next step

G4.21 — [historical assessment attribution](G421_HISTORY_ATTRIBUTION.md). Two archived XR-02 shared second-timeout checkpoints; exact historical model continuations and receipts revalidated before admission. Self versus peer attribution with identical assessment content, two repetitions per state; one withheld reference per state. Ten one-decision slots, no recovery controller, no new scenarios. Primary endpoint is successful primary-route reacquisition, not full-task recovery. Offline archived suffix certificate for matching action. Source-reviewed, local qualification pending. No automatic continuation or novel mechanism claim.

Run `python -I qualification/e2e/history_attribution.py qualify --downloads "$HOME/Downloads"` for offline checks; run phase repeats checks and requires explicit credit-only admission. Publish only `docs/research/evidence/g421/attribution.json`. Preserve historical files. Do not retry uncertain requests or tune on these exposed histories.

## Repository and workflow

Private repository: `kablewithak/recourse-gym`. Active research branch: `research/g416-external-transfer`. Local Windows PowerShell root: `C:\Users\kabom\Documents\Machine Learning\Machine Learning Workspace\recourse-gym`; activate `.\.venv\Scripts\Activate.ps1`. Local detached checkouts used for prior qualified runs. Use named branch and non-force push for the documentation/evidence update. Inspect actual branch and working tree before any command. Preserve all old source and archive hashes; the new extractor lives outside `src/recourse` so it does not change its historical source manifests.

Source originals: `$HOME\Downloads` (pinned archives), ignored `qualification/e2e/evidence/` (raw evidence). Never commit original ZIPs, databases, provider response bodies, private reasoning, secrets or arbitrary source/prompt payloads. No new service/dependency. Read [EVIDENCE_REGISTRY.json](EVIDENCE_REGISTRY.json) for exact known filenames/digests. G4.6 filename is uncertain; search by hash within the recorded filename pattern, not a guessed exact name.

Snapshot exports are append-only; `python -I qualification/e2e/research_evidence.py --downloads "$HOME\Downloads"` creates `docs/research/evidence/g418/`. Default requires all seven core archives. New snapshots use `--snapshot g419` (or another valid fresh ID); an explicitly incomplete snapshot uses `--allow-missing-core`, never as a silent fallback. Update registry with reviewed hashes before future extraction. Check staged paths, projected content and repository privacy before publishing. No raw records are executed. See [EVIDENCE_WORKFLOW.md](EVIDENCE_WORKFLOW.md) for limitations and testing.

At each milestone update this concise checkpoint, the registry and the relevant mechanism index. Keep the active checkpoint short. This is the continuity anchor, not a second project plan. Historical closeouts remain authoritative for their original protocol. New chat entry: “We're continuing RECOURSE. Read docs/research/CURRENT_STATE.md on research/g416-external-transfer and continue from the active gate.”
