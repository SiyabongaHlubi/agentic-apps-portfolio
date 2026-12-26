"""Offline scheduling algorithm extracted from the original pipeline; no provider integration."""
from datetime import date, datetime, time, timedelta, timezone
from collections import Counter
from bisect import bisect_left, insort
from zoneinfo import ZoneInfo
UTC = timezone.utc

def stamp(value):
    return value.astimezone(UTC).isoformat().replace('+00:00', 'Z')

def parse(value):
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None:
        raise ValueError('Timestamps must include a timezone')
    return result.astimezone(UTC)

def cadence_for_day(cfg, day):
    """Return effective wall-clock policy for a local calendar date."""
    future = cfg.get('future_cadence')
    if future and day >= date.fromisoformat(future['starts_on']):
        return future
    return cfg

def min_gap_for_pair(cfg, a, b):
    """Respect minimum spacing across a policy boundary."""
    zone = ZoneInfo(cfg['timezone'])
    return timedelta(hours=max((cadence_for_day(cfg, v.astimezone(zone).date()).get('min_release_gap_hours', 4) for v in (a, b))))

def allocate(count, scheduled, cfg, clock):
    """Plan mock release slots without moving existing entries."""
    if count <= 0:
        return []
    zone = ZoneInfo(cfg['timezone'])
    existing = sorted((parse(v['status']['publishAt']) for v in scheduled if v.get('status', {}).get('privacyStatus') == 'private' and v['status'].get('publishAt')))
    earliest = clock + timedelta(hours=cfg['lead_hours'])
    latest = max(existing, default=None)
    cursor = max(earliest, latest) if latest is not None else earliest
    future_policy = cfg.get('future_cadence')
    if future_policy and future_policy.get('fill_gaps'):
        cutover = datetime.combine(date.fromisoformat(future_policy['starts_on']), time.min, zone).astimezone(UTC)
        cursor = min(cursor, max(earliest, cutover - timedelta(microseconds=1)))
    counts = Counter((v.astimezone(zone).date() for v in existing if v > clock))
    day = cursor.astimezone(zone).date()
    result = []
    while len(result) < count:
        policy = cadence_for_day(cfg, day)
        slots = policy.get('weekday_slots', {}).get(str(day.weekday()), policy['slots'])
        for slot in sorted(slots):
            local = datetime.combine(day, time.fromisoformat(slot), zone)
            candidate = local.astimezone(UTC)
            if candidate.astimezone(zone).replace(tzinfo=None) != local.replace(tzinfo=None):
                continue
            if candidate <= earliest or counts[day] >= policy['daily_count']:
                continue
            if not policy.get('fill_gaps') and latest is not None and (candidate <= latest):
                continue
            idx = bisect_left(existing, candidate)
            before = existing[idx - 1] if idx else None
            after = existing[idx] if idx < len(existing) else None
            if before is not None and candidate - before < min_gap_for_pair(cfg, before, candidate) or (after is not None and after - candidate < min_gap_for_pair(cfg, candidate, after)):
                continue
            result.append(stamp(candidate))
            counts[day] += 1
            insort(existing, candidate)
            if len(result) == count:
                break
        day += timedelta(days=1)
    return result
