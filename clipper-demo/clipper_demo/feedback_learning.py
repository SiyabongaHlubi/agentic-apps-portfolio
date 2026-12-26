"""Local, bounded personalization from explicit human decisions only."""
from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

PAYOFF_TYPES = frozenset(("comedy", "gameplay_reversal", "creator_reaction",
                         "story_resolution", "insight"))
MIN_APPROVED = 3
MIN_REJECTED = 3
MIN_FEATURE = 4
MIN_SOURCES = 2
MAX_ADJUSTMENT = .025  # pairwise swing < one 1/15 editorial score step
RENDER_ROUNDING_SECONDS = .075
APPROVED, REJECTED = "approved", "rejected"


def source_identity(root: Path, source=None, url=None):
    if url:
        if not isinstance(url, str):
            return None
        try:
            parsed = urlsplit(url if "://" in url else "https://" + url)
            host = (parsed.hostname or "").lower()
        except ValueError:
            return None
        path = parsed.path.strip("/").split("/")
        if host == "youtu.be":
            ident = path[0]
        elif host in {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}:
            ident = (parse_qs(parsed.query).get("v", [""])[0] if path == ["watch"]
                     else path[1] if len(path) == 2 and path[0] in {"live", "shorts", "embed"} else "")
        else:
            # Never match on a display title (or strip unknown query parameters).
            return ("url", url) if parsed.scheme in {"https", "http"} and host else None
        return ("youtube", ident) if re.fullmatch(r"[A-Za-z0-9_-]{11}", ident) else None
    if isinstance(source, (str, Path)) and source:
        try:
            return ("local", str((root / source).resolve()))
        except (OSError, RuntimeError, ValueError):
            return None
    return None


def _valid_second(value, *, positive=False):
    # Bounds exclude nonfinite and absurd numbers before converting to float.
    return type(value) in (int, float) and (0 < value < 10**8 if positive else 0 <= value < 10**8)


def timing(clip):
    start = clip.get("source_start", clip.get("start") if not clip.get("source_url") else None)
    duration = clip.get("duration")
    if not _valid_second(start) or not _valid_second(duration, positive=True) or duration > 180:
        return None
    if "source_ranges" in clip:
        # Imported previews carry exact source spans but a probed container
        # duration. Reconcile one contiguous range only, then key its source
        # bounds, not possible frame/audio padding in the exported preview.
        ranges = clip["source_ranges"]
        if (not _valid_second(clip.get("source_start")) or type(ranges) is not list
                or len(ranges) != 1 or type(ranges[0]) is not list or len(ranges[0]) != 2):
            return None
        low, high = ranges[0]
        if not _valid_second(low) or not _valid_second(high) or not 0 < high - low <= 180:
            return None
        if abs(low - start) > RENDER_ROUNDING_SECONDS or abs((high - low) - duration) > RENDER_ROUNDING_SECONDS:
            return None
        start, duration = low, high - low
    key = round(start * 1000), round(duration * 1000)
    return key if key[1] else None


def duration_band(duration):
    return "under 20s" if duration < 20 else "20–34s" if duration < 35 else "35s+"


def _groups(manifest, root):
    groups = defaultdict(list)
    for job in manifest.get("jobs", []):
        for clip in job.get("clips", []):
            decision = clip.get("review")
            if decision not in (APPROVED, REJECTED, "deleted"):
                continue
            identity = source_identity(root, clip.get("source"), clip.get("source_url"))
            cut = timing(clip)
            if identity and cut:
                groups[(identity, cut)].append(clip)
    return groups


def _one(values):
    values = set(values)
    return next(iter(values)) if len(values) == 1 else None


def review_snapshot(manifest, root: Path, *, source=None, url=None):
    """Return same-source prior decisions and a cross-source profile, read-only."""
    groups = _groups(manifest, root)
    target = source_identity(root, source, url)
    history = {}
    type_labels, length_labels = [], []
    for (identity, cut), clips in groups.items():
        decided = [c for c in clips if c["review"] != "deleted"]
        decision = _one(c["review"] for c in decided)
        if identity == target:
            # Do not re-suggest a conflicting exact cut. Do not propagate its
            # conflict to neighboring versions, or count it as training data.
            history[cut] = decision or ("reviewed" if decided else REJECTED)
        # A boundary or duplicate verdict is not a negative label for the moment.
        if not decision or identity == target:
            continue  # Do not train on conflicting or evaluated-source scenes.
        content_decisions = [c for c in decided if c["review"] == APPROVED or
                             c.get("review_rejection_reason") == "not_a_highlight"]
        decision = _one(c["review"] for c in content_decisions)
        decided = content_decisions
        if not decision:
            continue
        kinds = _one(c.get("payoff_type") if isinstance(c.get("payoff_type"), str) else None
                     for c in decided)
        methods = {c.get("selection_method") for c in decided}
        if kinds in PAYOFF_TYPES and methods <= {"transcript", "manual"}:
            type_labels.append((identity, kinds, decision))
        # Never use manual or audio-only lengths as dialogue preferences.
        if methods == {"transcript"}:
            length_labels.append((identity, duration_band(cut[1] / 1000), decision))
    return history, {"payoff_type": _weights(type_labels), "duration": _weights(length_labels)}


def _weights(labels):
    pool = Counter(y for _, _, y in labels)
    active = pool[APPROVED] >= MIN_APPROVED and pool[REJECTED] >= MIN_REJECTED
    by_feature = defaultdict(list)
    for identity, feature, decision in labels:
        by_feature[feature].append((identity, decision))
    result = {"pool": dict(pool), "active": active, "features": {}}
    for feature, group in sorted(by_feature.items()):
        count = Counter(y for _, y in group)
        sources = len({i for i, _ in group})
        eligible = active and sources >= MIN_SOURCES and len(group) >= MIN_FEATURE
        baseline = pool[APPROVED] / len(labels)
        # Smooth toward observed cross-source base rate, not 50%.
        estimate = (count[APPROVED] + 8 * baseline) / (len(group) + 8)
        result["features"][feature] = {
            "approved": count[APPROVED], "rejected": count[REJECTED],
            "sources": sources, "eligible": eligible,
            "delta": round((estimate - baseline) * .10, 6) if eligible else 0.0,
        }
    return result


def preference(item, profile):
    """Return a bounded score adjustment and evidence for a reviewed candidate."""
    if not profile:
        return 0.0, {}
    keys = {"payoff_type": item.get("payoff_type"), "duration": duration_band(item["duration"])}
    reasons = {}
    for section, value in keys.items():
        match = profile.get(section, {}).get("features", {}).get(value)
        if match and match["delta"]:
            reasons[section] = {"feature": value, **match}
    delta = sum(r["delta"] for r in reasons.values())
    return round(min(MAX_ADJUSTMENT, max(-MAX_ADJUSTMENT, delta)), 6), reasons


