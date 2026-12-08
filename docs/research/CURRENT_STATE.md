# RECOURSE — current research checkpoint

Updated 2026-12-08. Read this file first in a new conversation. Follow the links only when relevant; do not load the entire evidence tree.

## Objective

See [NORTH_STAR.md](NORTH_STAR.md). The Facepalm Problem is the gap between demonstrated and realised capability. Historical interference is one candidate, not the thesis. The gym and recourse controller are instruments.

## State and evidence

- G4.13: 16/19 baseline vs 17/19 adaptive; one natural matched rescue, no observed harm. Generic also recovered. One transport-invalid acquisition.
- G4.14: 13/16 baseline vs 16/16 adaptive; three natural matched rescues, no harm. Deterministic comparator solved all six final-action checkpoints. Prefer deterministic control for that class.
- G4.15–17 external pilot: closed. Twelve assigned and attempted once; native 0/4 evaluable, one infrastructure-invalid; structured 6/6 evaluable, one infrastructure-invalid. Zero triggers and zero recovery comparisons. No causal comparison across protocols. No new benchmark engineering.
- G4.18: active. [Mechanism closeout audit](../G418_MECHANISM_AUDIT.md) completed at df4735afe1d57861b55f8937b0af0ca8b6ed7186. Internal trace review awaits the exported evidence snapshot; external traces already reviewed. Premature abandonment is the lead phenomenon, not an established mechanism. Do not repeat completed live campaigns.
- Finance: USD 0.71105564 estimated settled, USD 3.84860160 unresolved reservations, USD 4.55965724 aggregate exposure, USD 5.44034276 headroom under the existing USD 10 guard. No new live authorization in this checkpoint. Credit-only/no paid fallback/no uncertain retries. The flag is not provider billing verification.

## Active next step

1. Read [evidence/g418/index.json](evidence/g418/index.json) after the operator publishes the snapshot. Check `core_complete`; missing archives are not negative evidence. If absent, the bootstrap is not yet executed.
2. Use [mechanisms/premature_abandonment.json](mechanisms/premature_abandonment.json) to retrieve only the relevant campaign indexes and records. Compare target-063 and RC-01 with their public histories, actual proposals, outcome/feasibility evidence, and controls. Distinguish unchanged replay (sampling remains viable) from externally elicited recovery. Review the other five selected premature-stop targets without selectively omitting failures.
3. Check [permission neglect](mechanisms/permission_neglect.json), [history interference](mechanisms/history_interference.json), and [terminal budget](mechanisms/terminal_budget.json) only where they discriminate competing explanations. No new synthetic bank.
4. Produce an evidence-backed case-level audit, then decide whether to freeze one recognition experiment as described in [autonomous recognition](mechanisms/autonomous_recognition.json). Recognition elicitation is not spontaneous metacognition. Do not run inference during the audit.

## Repository and workflow

Private repository: `kablewithak/recourse-gym`. Active research branch: `research/g416-external-transfer`. Local Windows PowerShell root: `C:\Users\kabom\Documents\Machine Learning\Machine Learning Workspace\recourse-gym`; activate `.\.venv\Scripts\Activate.ps1`. Local detached checkouts used for prior qualified runs. Use named branch and non-force push for the documentation/evidence update. Inspect actual branch and working tree before any command. Preserve all old source and archive hashes; the new extractor lives outside `src/recourse` so it does not change its historical source manifests.

Source originals: `$HOME\Downloads` (pinned archives), ignored `qualification/e2e/evidence/` (raw evidence). Never commit original ZIPs, databases, provider response bodies, private reasoning, secrets or arbitrary source/prompt payloads. No new service/dependency. Read [EVIDENCE_REGISTRY.json](EVIDENCE_REGISTRY.json) for exact known filenames/digests. G4.6 filename is uncertain; search by hash within the recorded filename pattern, not a guessed exact name.

Snapshot exports are append-only; `python -I qualification/e2e/research_evidence.py --downloads "$HOME\Downloads"` creates `docs/research/evidence/g418/`. Default requires all seven core archives. New snapshots use `--snapshot g419` (or another valid fresh ID); an explicitly incomplete snapshot uses `--allow-missing-core`, never as a silent fallback. Update registry with reviewed hashes before future extraction. Check staged paths, projected content and repository privacy before publishing. No raw records are executed. See [EVIDENCE_WORKFLOW.md](EVIDENCE_WORKFLOW.md) for limitations and testing.

At each milestone update this concise checkpoint, the registry and the relevant mechanism index. Keep the active checkpoint short. This is the continuity anchor, not a second project plan. Historical closeouts remain authoritative for their original protocol. New chat entry: “We're continuing RECOURSE. Read docs/research/CURRENT_STATE.md on research/g416-external-transfer and continue from the active gate.”
