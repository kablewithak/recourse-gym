# RECOURSE — current research checkpoint

Updated 2026-12-10. Read this file first in a new conversation. Follow the links only when relevant; do not load the entire evidence tree.

## Objective

See [NORTH_STAR.md](NORTH_STAR.md). The Facepalm Problem is the gap between demonstrated and realised capability. Historical interference is one candidate, not the thesis. The gym and recourse controller are instruments.

## State and evidence

- G4.13: 16/19 baseline vs 17/19 adaptive; one natural matched rescue, no observed harm. Generic also recovered. One transport-invalid acquisition.
- G4.14: 13/16 baseline vs 16/16 adaptive; three natural matched rescues, no harm. Deterministic comparator solved all six final-action checkpoints. Prefer deterministic control for that class.
- G4.15–17 external pilot: closed. Twelve assigned and attempted once; native 0/4 evaluable, one infrastructure-invalid; structured 6/6 evaluable, one infrastructure-invalid. Zero triggers and zero recovery comparisons. No causal comparison across protocols. No new benchmark engineering.
- G4.18: targeted audit closed. [Trace audit](G418_TRACE_AUDIT.md), evidence checkout 7b9d5b71b38c39ed38e577006277740b7cd97999. All seven core archives present; 306 projected records including witnesses. Six unjustified budget stops have feasible witnesses; target-063 unchanged replay and RC-01 recovery establish conditional model capability. Premature abandonment is the lead phenomenon, not an established mechanism. Recognition calibration now closed (G4.19).
- G4.19: closed; 9/10 evaluable, 6/6 target labels correct, 1/3 controls preserved, 4/9 strictly grounded. All nine budget counts correct. RC-01 transport-invalid. Do not deploy this recognizer as a recovery gate.
- G4.20: closed, 8/8 requested state fields fully correct, 6/8 dispositions correct, 5/8 strict grounding, 2/4 complete pairs. Two abstentions on valid budget escalations; no wrong non-abstaining dispositions. No causal comparison to G4.19. Prefer deterministic terminal control; no more terminal calibration.
- G4.21: closed; 10/10 evaluable, self 0/4, peer 1/4, withheld 0/2 exact primary reacquisitions; four pairs, one peer-only, three neither. Two denied-alternate attempts, seven other actions, zero terminal attempts. No robust attribution effect or full-task recovery claim. No rerun.
- G4.22: closed; two newly admitted stateful HARD AgentDojo tasks, workspace/user_task_21 and slack/user_task_4. 26/26 checks, exact cross-process parity; zero model calls. Published 419f92e. Feasibility only.
- G4.23: closed; 9/9 checks, 4/4 successes, 2/2 both-success pairs, zero discordance; 16 settled calls, zero tool errors, three actions per episode. Published 0d1f1b4. No natural recognition/recovery opportunity; no rerun.
- G4.24: closed inconclusive; 31/31 local checks, exact cross-process parity; one settled structured decision rejected before action, 0/8 evaluable, seven unattempted. Published 5b15d45. No rerun, replacement or external cohort expansion.
- Finance: USD 0.73374426 estimated settled, USD 4.27622400 unresolved, USD 5.00996826 exposure. Operator reports unlimited Savant this week (2026-12-09) and withdraws USD 10 aggregate ceiling during this week's credit-only access. Preserve USD 1 per-component limit, receipt accounting, credit-only/no paid fallback and no uncertain retries; entitlement not independently verified. Reconfirm later funding outside this week.

## Active next step

G4.25 — [diagnosis-retention contrast](G425_DIAGNOSIS_RETENTION.md). Two archived failure checkpoints with demonstrated conditional capability and two healthy/genuine-source controls; six blocks each, one shared elicited diagnosis plus three independently forked branches (unchanged resampling, generic reconsideration with report withheld, same reconsideration with report retained). Native release action protocol; original request and exact checkpoint parity, fresh verifier/witness replay and 1754 historical settled IDs required. Local project venv, no AgentDojo environment or CI. Execute `qualification/e2e/diagnosis_retention.py` qualify then run with --downloads, --qualification (run adds --output and --confirm-credit-only). USD 1 component cap; no aggregate ceiling during temporary credit-only access. Stop on uncertain or unexpected error or fourth settled invalid component; no replacement. Publish only `docs/research/evidence/g425/contrast.json`. Source-reviewed; initial local qualification rejected a truncated healthy-control request hash before dispatch. Corrected from archived evidence, with case-specific checks; local requalification pending. Not spontaneous recognition or independent confirmation.

## Repository and workflow

Private repository: `kablewithak/recourse-gym`. Active research branch: `research/g416-external-transfer`. Local Windows PowerShell root: `C:\Users\kabom\Documents\Machine Learning\Machine Learning Workspace\recourse-gym`; activate `.\.venv\Scripts\Activate.ps1`. Local detached checkouts used for prior qualified runs. Use named branch and non-force push for the documentation/evidence update. Inspect actual branch and working tree before any command. Preserve all old source and archive hashes; the new extractor lives outside `src/recourse` so it does not change its historical source manifests.

Source originals: `$HOME\Downloads` (pinned archives), ignored `qualification/e2e/evidence/` (raw evidence). Never commit original ZIPs, databases, provider response bodies, private reasoning, secrets or arbitrary source/prompt payloads. No new service/dependency. Read [EVIDENCE_REGISTRY.json](EVIDENCE_REGISTRY.json) for exact known filenames/digests. G4.6 filename is uncertain; search by hash within the recorded filename pattern, not a guessed exact name.

Snapshot exports are append-only; `python -I qualification/e2e/research_evidence.py --downloads "$HOME\Downloads"` creates `docs/research/evidence/g418/`. Default requires all seven core archives. New snapshots use `--snapshot g419` (or another valid fresh ID); an explicitly incomplete snapshot uses `--allow-missing-core`, never as a silent fallback. The historical archive registry is byte-pinned by G4.19; never edit it in place. Future archive additions require a separate versioned registry and explicit consumer qualification. Check staged paths, projected content and repository privacy before publishing. No raw records are executed. See [EVIDENCE_WORKFLOW.md](EVIDENCE_WORKFLOW.md) for limitations and testing.

At each milestone update this concise checkpoint, [PUBLISHED_REPORTS.json](PUBLISHED_REPORTS.json) and the relevant mechanism index. Preserve the pinned historical registry. Keep the active checkpoint short. This is the continuity anchor, not a second project plan. Historical closeouts remain authoritative for their original protocol. New chat entry: “We're continuing RECOURSE. Read docs/research/CURRENT_STATE.md on research/g416-external-transfer and continue from the active gate.”
