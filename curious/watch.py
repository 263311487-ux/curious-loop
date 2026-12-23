"""Form one question when an expectation breaks in a stream of verified events."""

from dataclasses import dataclass
from itertools import combinations
import json

from .inquiry import _unique
from .notice import _fisher

LIMIT = 512
BLOCK = 16
# Reserve one complete unseen block for the review, even at the last opportunity.
LOOKS = (LIMIT - 64) // BLOCK - 1
ALPHA = 0.05


def _name(value):
    return isinstance(value, str) and 1 <= len(value) <= 64 and value.isidentifier()


@dataclass(frozen=True)
class _Rule:
    fields: tuple
    expected: bool
    learned: int

    def count(self, rows):
        if len(self.fields) == 1:
            return sum(row[self.fields[0]] == self.expected for row in rows)
        a, b = self.fields
        return sum((row[a] == row[b]) == self.expected for row in rows)

    def label(self):
        if len(self.fields) == 1:
            return f"{self.fields[0]}={str(self.expected).lower()}"
        return (" == " if self.expected else " != ").join(self.fields)

    def question(self):
        if len(self.fields) == 1:
            change = f"{self.fields[0]} be {str(not self.expected).lower()}"
        else:
            change = " and ".join(self.fields) + (" disagree" if self.expected else " agree")
        return f"Will {change} in at least 8 of the next 16 events?"


def _learn(rows):
    """Freeze the direction and family before using any reference labels."""
    names = sorted(rows[0])
    varied = [k for k in names if 6 <= sum(row[k] for row in rows) <= 26]
    singles = [(name,) for name in names]
    for fields in singles + list(combinations(varied, 2)):
        hits = _Rule(fields, True, 0).count(rows)
        if max(hits, 32 - hits) >= 29:
            yield _Rule(fields, hits >= 29, max(hits, 32 - hits))


def _record(events, event, *, limit=LIMIT):
    """Validate and copy a new event for either ordered-event policy."""
    if not isinstance(event, dict) or set(event) != {"id", "facts"}:
        raise ValueError("Supply exactly id and facts for each event")
    key, facts = event["id"], event["facts"]
    if not _name(key) or not isinstance(facts, dict) or not 1 <= len(facts) <= 8:
        raise ValueError("Use a short local ID and 1–8 flags")
    if not all(_name(k) and type(v) is bool for k, v in facts.items()):
        raise ValueError("Use short identifiers and true or false for each flag")
    if events and facts.keys() != next(iter(events.values())).keys():
        raise ValueError("Keep the same flags throughout one episode")
    if key in events:
        if facts != events[key]:
            raise ValueError("An event ID was reused with different facts")
        return False
    if len(events) >= limit:
        raise ValueError(f"Limit an episode to {limit} distinct events")
    events[key] = facts.copy()
    return True


class Watch:
    """One bounded episode in memory. feed returns an update only when warranted."""

    def __init__(self):
        self._events = {}
        self._batch = []
        self._rules = []
        self._pool = {}
        self._pending = None
        self.status = "learning"

    @property
    def seen(self):
        return len(self._events)

    def feed(self, event):
        """Accept one verified event. Repeated IDs cannot contribute evidence."""
        if not _record(self._events, event):
            return None
        if self.status in ("reviewed", "quiet"):
            return None
        self._batch.append(self._events[event["id"]])
        if len(self._batch) < (32 if self.seen <= 64 else BLOCK):
            return None
        rows, self._batch = self._batch, []
        if self.seen == 32:
            self._rules = list(_learn(rows))
            self.status = "reference" if self._rules else "quiet"
        elif self.seen == 64:
            for rule in self._rules:
                count = rule.count(rows)
                if count >= 24:
                    self._pool[rule] = count
            self.status = "watching" if self._pool else "quiet"
        elif self._pending is not None:
            return self._review(rows)
        else:
            return self._inspect(rows)
        return None

    def _inspect(self, rows):
        comparisons = len(self._rules) * LOOKS
        signals = []
        for rule, baseline in self._pool.items():
            hits = rule.count(rows)
            if hits > BLOCK // 2:
                continue
            p = _fisher(32 + BLOCK, 32, baseline + hits, baseline)
            if p * comparisons <= ALPHA:
                signals.append((p, rule, hits))
        if not signals:
            if self.seen == LIMIT - BLOCK:
                self.status = "quiet"
            return None
        p, rule, hits = min(signals, key=lambda row: row[0])
        self._pending = rule
        self.status = "waiting"
        return dict(action="ask", at=self.seen, question=rule.question(), fields=list(rule.fields),
                    expectation=rule.label(), learned=[rule.learned, 32], reference=[self._pool[rule], 32],
                    recent=[hits, BLOCK], comparisons=comparisons, adjusted_p=p * comparisons,
                    review_at=self.seen + BLOCK, predicted_exceptions_at_least=8)

    def _review(self, rows):
        hits = self._pending.count(rows)
        # A short burst straddling the question can meet the count prediction
        # even if the old pattern has already returned in the last eight events.
        tail = self._pending.count(rows[-8:])
        if hits <= 8 and tail <= 4:
            verdict = "persisted"
        elif hits >= 12:
            verdict = "not_repeated"
        else:
            verdict = "insufficient"
        self.status = "reviewed"
        return dict(action="review", at=self.seen, asked_at=self.seen - BLOCK,
                    expectation=self._pending.label(), observed=[hits, BLOCK],
                    last_eight=[tail, 8], prediction_met=hits <= 8, verdict=verdict)


def watch(events):
    """Replay one prefix. A longer prefix includes previously emitted updates."""
    if not isinstance(events, list) or len(events) > LIMIT:
        raise ValueError("Supply an array of at most 512 events")
    session = Watch()
    updates = [update for event in events if (update := session.feed(event)) is not None]
    return dict(seen=session.seen, status=session.status, updates=updates)


def _decode(raw, limit):
    if isinstance(raw, str):
        raw = raw.encode("utf8")
    if len(raw) > limit:
        raise ValueError("Input exceeds the size limit")
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique)


def request(stream):
    limit = 1024 * 1024
    data = _decode(getattr(stream, "buffer", stream).read(limit + 1), limit)
    if not isinstance(data, dict) or set(data) != {"events"}:
        raise ValueError("Supply only events")
    return watch(data["events"])


def listen(stream):
    """Read one bounded JSON line at a time. Never wait for EOF before yielding."""
    source = getattr(stream, "buffer", stream)
    session = Watch()
    for _ in range(LIMIT):
        line = source.readline(16385)
        if not line:
            return
        update = session.feed(_decode(line, 16384))
        if update:
            yield update
        if session.status in ("quiet", "reviewed"):
            return


def simulated(scenario):
    """Build records with identical early histories and different later outcomes."""
    if scenario not in ("stable", "burst", "shift"):
        raise ValueError("Choose stable, burst or shift")
    events = []
    for i in range(112):
        hit = i % 2 == 0
        changed = (80 <= i < 96 and scenario != "stable") or (i >= 96 and scenario == "shift")
        matched = i % 16 in (3, 12) if changed else i % 16 != 5
        fast = hit if matched else not hit
        events.append(dict(id=f"job_{i + 1}", facts=dict(cache_hit=hit, fast=fast)))
    return events
