"""Metadata-only title outcome advisory. No I/O, side effects, NLP, or ranking.

The caller supplies an explicit claim review tied to the exact proposed title.
Evidence is an editor's recorded event assertion within this exact cut, not a
model score. A positive advisory means the structured assertions agree, not
that the function independently watched or verified the footage.
"""
from dataclasses import dataclass
from math import isfinite
from typing import Literal

Stage = Literal['attempt_or_setup', 'immediate_outcome_or_objective_transition',
                'completed_main_claim', 'unknown']
Scope = Literal['local', 'broader']
Result = Literal['fulfilled', 'not_fulfilled', 'unknown']
Mode = Literal['attempt', 'outcome']

@dataclass(frozen=True)
class Claim:
    fragment: str
    event: str  # explicitly normalized actor/action/object identity; no fuzzy match
    scope: Scope
    mode: Mode
    result: Result = 'unknown'

@dataclass(frozen=True)
class TitleReview:
    title: str
    claims: tuple[Claim, ...]
    coverage_confirmed: bool = False  # all factual promises reviewed by editor

@dataclass(frozen=True)
class Evidence:
    cut_id: str  # exact candidate/export identity, not simply source VOD
    event: str
    scope: Scope
    stage: Stage
    result: Result
    note: str  # actual observed endpoint, including explicit failure if any
    reference: str  # durable provenance reference, not analytics or score
    start: float  # observed interval, replay-relative; not inferred by this function
    end: float

@dataclass(frozen=True)
class Advisory:
    status: Literal['supported_as_annotated', 'warning', 'manual_check']
    reasons: tuple[str, ...]
    stages: tuple[Stage, ...] = ()


def inspect_title(title: str, reviewed: TitleReview | None,
                  evidence: tuple[Evidence, ...], cut_start: float,
                  cut_end: float, cut_id: str) -> Advisory:
    """Compare exact title review to matching, in-cut evidence.

    Stale/unknown/malformed inputs are manual checks. Unsupported assertions
    are warnings; neither is a publishing/review gate. Completion semantics
    are relative to the explicitly identified event and scope, including a
    local failure. Unknown is never assumed to mean failure or negation.
    """
    def manual(reason):
        return Advisory('manual_check', (reason,))

    stages_valid = {'attempt_or_setup', 'immediate_outcome_or_objective_transition',
                    'completed_main_claim', 'unknown'}
    scopes = {'local', 'broader'}
    results = {'fulfilled', 'not_fulfilled', 'unknown'}
    if not title.strip() or reviewed is None or reviewed.title != title:
        return manual('Review the exact current title; no matching claim annotation.')
    if not reviewed.coverage_confirmed or not reviewed.claims:
        return manual('Confirm all factual title promises and their scope explicitly.')
    if not cut_id.strip() or not (isfinite(cut_start) and isfinite(cut_end) and 0 <= cut_start < cut_end):
        return manual('Exact cut interval is unavailable.')
    if any(not c.fragment.strip() or c.fragment not in title or not c.event.strip()
           or c.scope not in scopes or c.mode not in {'attempt', 'outcome'}
           or c.result not in results or (c.mode == 'outcome' and c.result == 'unknown')
           or (c.mode == 'attempt' and c.result != 'unknown') for c in reviewed.claims):
        return manual('Claim annotations are incomplete or not tied to the current title.')
    valid, missing, warnings, matched = [], [], [], []
    for e in evidence:
        if (e.cut_id == cut_id and e.event.strip() and e.note.strip() and e.reference.strip()
            and e.scope in scopes and e.stage in stages_valid and e.result in results
            and isfinite(e.start) and isfinite(e.end) and cut_start <= e.start <= e.end <= cut_end and e.start < cut_end
            and (e.stage not in {'attempt_or_setup', 'unknown'} or e.result == 'unknown')):
            valid.append(e)
    for c in reviewed.claims:
        observed = [e for e in valid if (e.event, e.scope) == (c.event, c.scope)]
        if not observed:
            # Do not convert a broad claim into a local outcome; nor assume the
            # action failed just because the cut ends before its resolution.
            missing.append(f'{c.fragment}: no matching in-cut evidence for this event/scope.')
            continue
        known = [e for e in observed if e.stage != 'unknown']
        if c.mode == 'attempt':
            # Attempt is supported by an explicitly observed attempt or outcome
            # of this event; no claim about result follows from it.
            if known:
                matched.extend(e.stage for e in known)
            else:
                missing.append(f'{c.fragment}: event evidence is unresolved.')
            continue
        permitted = {'completed_main_claim'}
        if c.scope == 'local':
            permitted.add('immediate_outcome_or_objective_transition')
        endpoints = [e for e in known if e.stage in permitted and e.result != 'unknown']
        if not endpoints:
            if known:
                warnings.append(f'{c.fragment}: documented attempt/local transition is not a confirmed {c.scope} outcome.')
            else:
                missing.append(f'{c.fragment}: outcome remains unknown; no positive or negative conclusion.')
            continue
        terminal_results = {e.result for e in endpoints}
        if len(terminal_results) != 1:
            missing.append(f'{c.fragment}: conflicting endpoint annotations; reconcile manually.')
        elif terminal_results != {c.result}:
            warnings.append(f'{c.fragment}: documented endpoint contradicts the proposed result.')
        else:
            matched.extend(e.stage for e in endpoints)
    stages = tuple(dict.fromkeys(matched))
    if warnings:
        return Advisory('warning', tuple(warnings + missing), stages)
    if missing:
        return Advisory('manual_check', tuple(missing), stages)
    return Advisory('supported_as_annotated', ('Exact title claims agree with recorded in-cut evidence; footage still needs human review.',), stages)
