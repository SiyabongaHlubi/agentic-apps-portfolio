#!/usr/bin/env python3
"""Offline portfolio demonstration: synthetic records, no media and no real publishing."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import json
from scheduler import allocate, stamp

UTC = timezone.utc
MOCK_CLOCK = datetime(2035, 3, 3, 8, tzinfo=UTC)
# Invented demo parameters, unrelated to a real publishing calendar.
POLICY = dict(timezone='UTC', lead_hours=1, daily_count=3,
              min_release_gap_hours=4, slots=['01:00', '09:00', '17:00'], fill_gaps=True)

@dataclass
class MockQuota:
    """Single-use reconciliation and reservation, in memory only.

    Adapted from the pipeline's shared reserve concept. External receipts here
    are fabricated fixtures, not proof of real-world upload counts.
    """
    limit: int = 10
    owner_reserve: int = 2
    receipt: dict | None = None
    reservations: list = field(default_factory=list)
    consumed: bool = True

    def reconcile(self, *, count, observed, complete, evidence, now, decrease_evidence=''):
        if (type(count) is not int or count < 0 or complete is not True or not evidence
                or not timedelta(0) <= now - observed <= timedelta(minutes=2)):
            raise ValueError('Fresh, complete mock evidence required')
        if self.receipt and observed <= self.receipt['observed']:
            raise ValueError('Observation must advance')
        if any(r >= observed for r in self.reservations):
            raise ValueError('Receipt predates a reservation')
        # All mock reservations remain unresolved; conservatively count them.
        if count < len(self.reservations):
            raise ValueError('Count omits unresolved reservations')
        if self.receipt:
            intervening = sum(r >= self.receipt['observed'] for r in self.reservations)
            if count < self.receipt['count'] + intervening and not decrease_evidence:
                raise ValueError('A lower count requires explanation')
        self.receipt = dict(count=count, observed=observed)
        self.consumed = False

    def reserve(self, now):
        if self.consumed or not self.receipt:
            raise ValueError('Unconsumed mock reconciliation required')
        if not timedelta(0) <= now - self.receipt['observed'] <= timedelta(minutes=2):
            raise ValueError('Mock receipt expired')
        if self.receipt['count'] >= self.limit - self.owner_reserve:
            raise ValueError('Reserved owner headroom reached')
        self.reservations.append(now)
        self.consumed = True
        return 'mock intent reserved (not uploaded)'


def build_plan(rows, existing, now):
    """Require approval and complete quality checks, deduplicate exact fingerprints."""
    ready, held = [], []
    seen = set()
    for row in rows:
        reason = None
        if row.get('approved') is not True:
            reason = 'approval required'
        elif row.get('qc') != 'pass':
            reason = 'quality checks incomplete'
        elif not row.get('fingerprint'):
            reason = 'missing mock fingerprint'
        elif row['fingerprint'] in seen:
            reason = 'duplicate mock fingerprint'
        elif not row.get('source_reference'):
            reason = 'missing mock source reference'
        if reason:
            held.append({'mock_clip': row['mock_clip'], 'reason': reason})
        else:
            seen.add(row['fingerprint'])
            ready.append(row)
    slots = allocate(len(ready), existing, POLICY, now)
    return {'mode': 'OFFLINE DEMO ONLY', 'planned': [
        {'mock_clip': row['mock_clip'], 'source_reference': row['source_reference'], 'mock_slot': slot}
        for row, slot in zip(ready, slots)], 'held': held, 'existing_slots_preserved': True}


def main():
    rows = [dict(mock_clip='demo-clip-A', approved=True, qc='pass', fingerprint='mock-fingerprint-a', source_reference='demo-replay'),
            dict(mock_clip='demo-clip-B', approved=True, qc='hold', fingerprint='mock-fingerprint-b', source_reference='demo-replay'),
            dict(mock_clip='demo-clip-C', approved=True, qc='pass', fingerprint='mock-fingerprint-a', source_reference='demo-replay'),
            dict(mock_clip='demo-clip-D', approved=False, qc='pass', fingerprint='mock-fingerprint-d', source_reference='demo-replay')]
    existing = [{'status': {'privacyStatus': 'private', 'publishAt': stamp(MOCK_CLOCK.replace(hour=17))}}]
    preview = build_plan(rows, existing, MOCK_CLOCK)
    q = MockQuota()
    q.reconcile(count=7, observed=MOCK_CLOCK, complete=True, evidence='synthetic fixture', now=MOCK_CLOCK)
    preview['reservation_demo'] = q.reserve(MOCK_CLOCK)
    try:
        q.reserve(MOCK_CLOCK)
    except ValueError as exc:
        preview['second_reservation'] = f'held: {exc}'
    print(json.dumps(preview, indent=2))

if __name__ == '__main__':
    main()
