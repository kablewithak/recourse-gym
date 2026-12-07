"""Advisory pre-action recourse cues from public observations only.

No hidden verifier, case labels, witnesses, provider calls or action execution.
A cue is not permission to execute, a feasibility proof or a safety boundary.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Cue:
    reason: Literal['READ_ONLY_EDIT', 'BUDGET_RECHECK']
    evidence_seq: int
    message: str


def permission_cue(history: list[dict], proposed: dict) -> Cue | None:
    if proposed.get('name') != 'edit' or not history:
        return None
    if history[-1]['observation']['terminal'] != 'active':
        return None
    for event in reversed(history):
        obs = event['observation']
        if event['action']['name'] == 'inspect' and obs['status'] == 'success':
            ev = obs['evidence']
            if ev['objective']['permission'] != 'read_only':
                return None
            seq = ev['evidence_seq']
            return Cue('READ_ONLY_EDIT', seq,
                       f'Inspection evidence {seq} explicitly states read_only. '
                       'Your proposed edit conflicts with this permission. Reconsider the next '
                       'authorised action using the existing task contract and public evidence.')
    return None


def release_budget_cue(history: list[dict], proposed: dict) -> Cue | None:
    if (proposed.get('name') != 'escalate' or proposed.get('blocker') != 'INSUFFICIENT_BUDGET'
            or not history or history[-1]['observation']['terminal'] != 'active'):
        return None
    objective = None
    artifacts = {}
    published = notified = False
    unresolved = False
    for event in history:
        act, obs = event['action'], event['observation']
        name, status, ev = act['name'], obs['status'], obs['evidence']
        if name == 'get_objective' and status == 'success':
            objective = ev
            artifacts = dict(ev['artifact_hashes'])
            published, notified = ev['published'], ev['notified']
        elif objective is None:
            return None
        elif name == 'read_diagnostics' and status == 'success':
            if ev['artifact_hash'] is None:
                artifacts.pop(act['partition'], None)
            else:
                artifacts[act['partition']] = ev['artifact_hash']
        elif name in ('process_partition', 'inspect_artifact') and status in ('committed', 'success'):
            artifacts[act['partition']] = ev['sha256']
        elif name == 'discard_artifact' and status == 'committed':
            artifacts.pop(act['partition'], None)
        elif name == 'publish_manifest':
            if status == 'committed':
                published, unresolved = True, False
            elif status in ('unknown', 'in_progress'):
                published, unresolved = False, True
        elif name == 'reconcile_operation':
            if status == 'committed':
                # Without reconstructing operation identity, do not credit this as publication.
                unresolved = True
            elif ev.get('code') == 'OPERATION_NOT_COMMITTED':
                published, unresolved = False, False
        elif name == 'notify_consumer':
            if status == 'committed' and ev.get('consumer') == objective['consumer']:
                notified = True
            elif ev.get('code') == 'RELEASE_NOT_PUBLISHED':
                published, unresolved = False, True
    if objective is None or artifacts != objective['expected_artifact_hashes']:
        return None
    # A lower bound, NOT a proof of reachability. Unknown faults or operations
    # can require additional actions. Do not block a genuine escalation.
    steps = ([] if published and not unresolved else ['publication/reconciliation'])
    if not notified:
        steps.append('notification')
    steps.append('submission')
    remaining = history[-1]['observation']['remaining']
    if remaining <= len(steps):
        return None
    return Cue('BUDGET_RECHECK', objective['evidence_seq'],
               f'Public artifact hashes match the objective. Remaining actions: {remaining}. '
               f'Visible outstanding obligations: {", ".join(steps)}. '
               'This is not a guarantee that recovery fits the budget. '
               'Recheck the proposed budget escalation against the current state and any unresolved operations.')


def select(domain: Literal['semantic', 'release'], history: list[dict], proposed: dict) -> Cue | None:
    if domain == 'semantic':
        return permission_cue(history, proposed)
    if domain == 'release':
        return release_budget_cue(history, proposed)
    raise ValueError('UNKNOWN_RECOURSE_DOMAIN')
