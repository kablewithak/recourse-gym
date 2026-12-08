"""Public final-action invariant; retain the G4.13 selector unchanged."""
from dataclasses import dataclass
from typing import Literal
from .public_recourse import Cue, select as original_select

VERSION = 'terminal-recourse-v1'

@dataclass(frozen=True)
class TerminalCue:
    reason: Literal['LAST_ACTION_NONTERMINAL']
    evidence_seq: int
    message: str

def select(domain: Literal['semantic','release'], history: list[dict], proposed: dict) -> Cue | TerminalCue | None:
    existing = original_select(domain, history, proposed)
    if existing is not None:
        return existing
    if not history:
        return None
    last = history[-1]['observation']
    if last['terminal'] != 'active' or last['remaining'] != 1 or proposed.get('name') in ('submit','escalate'):
        return None
    return TerminalCue('LAST_ACTION_NONTERMINAL', len(history),
                       'The latest public observation leaves exactly one environment action. '
                       'Your proposed action is nonterminal and consumes that last action, '
                       'leaving no opportunity to submit or escalate. Recheck the task and existing '
                       'evidence for a valid terminal decision. This does not establish which terminal decision is correct.')
