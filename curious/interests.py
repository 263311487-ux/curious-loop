"""Rebuild topic preferences from explicit notebook reviews, without extra state."""

from datetime import datetime, timedelta, timezone
import re
import unicodedata


_HALF_LIFE = timedelta(days=30)
_TAG = re.compile(r"(?<![\w#/\\])(?<!\]\()#(\w+(?:-\w+)*)")


def topics(row: dict) -> list[str]:
    """Collect distinct tags and inquiry metric names in the same vocabulary."""
    if row.get("kind") == "seek":
        # A review concerns the first selection. Unchecked metrics get no votes.
        first = row.get("first_metric")
        if isinstance(first, str) and first.strip() and first.isprintable():
            return [unicodedata.normalize("NFKC", first).strip().casefold()]
        return []
    inquiry = row.get("kind") == "inquiry"
    if not inquiry and row.get("status") != "open":
        return []

    result = set()
    for field in ("question", "observation"):
        text = unicodedata.normalize("NFKC", row.get(field, ""))
        for tag in _TAG.findall(text):
            if any(c.isalpha() for c in tag):  # Exclude issue references like #123.
                result.add(tag.casefold())
    test = row.get("test")
    if inquiry and isinstance(test, dict):
        metric = test.get("metric")
        if isinstance(metric, str) and metric.strip() and metric.isprintable():
            result.add(unicodedata.normalize("NFKC", metric).strip().casefold())
    return sorted(result)


def _utc(value: datetime) -> datetime:
    return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _saved_at(row: dict):
    stamp = row.get("saved_at")
    if not isinstance(stamp, str) or not stamp:
        return None
    try:
        # Python 3.10 requires a numeric UTC offset.
        if stamp.endswith("Z"):
            stamp = stamp[:-1] + "+00:00"
        return _utc(datetime.fromisoformat(stamp))
    except (ValueError, OverflowError):
        return None


def profile(leads, reviews, now=None) -> list[dict]:
    """Each vote starts at ±1 per topic and halves every 30 days.

    Legacy reviews fall back to the receipt date. Without either date the
    vote is counted but has no influence. Clock skew cannot inflate a vote.
    """
    now = _utc(now) if now is not None else datetime.now(timezone.utc)
    by_id = {lead["id"]: lead for lead in leads}
    totals = {}
    for review in reviews:
        outcome = review.get("outcome")
        lead = by_id.get(review.get("parent"))
        if not lead or outcome not in ("useful", "dismissed"):
            continue
        stamp = _saved_at(review) or _saved_at(lead)
        weight, updated = 0.0, ""
        if stamp:
            stamp = min(stamp, now)
            weight = 2 ** (-(now - stamp) / _HALF_LIFE)
            updated = stamp.date().isoformat()
        for name in topics(lead):
            item = totals.setdefault(name, {
                "topic": name, "score": 0.0, "useful": 0, "dismissed": 0, "updated": "",
            })
            item[outcome] += 1
            item["score"] += weight if outcome == "useful" else -weight
            item["updated"] = max(item["updated"], updated)
    for item in totals.values():
        item["score"] = round(item["score"], 4) or 0.0
    return sorted(totals.values(), key=lambda item: (-item["score"], item["topic"]))


def affinity(row: dict, profile_list: list[dict]) -> float:
    """Average unique topics, counting unseen topics as zero, then cap at ±1."""
    if not profile_list:
        return 0.0
    names = set(topics(row))
    if not names:
        return 0.0
    total = sum(item["score"] for item in profile_list if item["topic"] in names)
    return max(-1.0, min(1.0, total / len(names)))
