"""Generate one falsifiable next-event goal at a time from unlabelled flags."""

from dataclasses import dataclass
from itertools import permutations
from math import comb
from random import Random

from .watch import LIMIT, _decode, _record

PAIRS = 32
BATCH = 2 * PAIRS
LOOKS = LIMIT // BATCH - 1
MIN_SIDE = 6
HITS = 24
GAIN = 0.05


def _tail(groups):
    """One-sided exact probability for total matches under conditional independence.

    Within each value of the target's current state, fix both margins and
    permute the next labels. Count assignments with at least as many matches.
    """
    counts = {0: 1}
    observed = 0
    for pairs in groups:
        n = len(pairs)
        a = sum(x for x, _ in pairs)
        b = sum(y for _, y in pairs)
        observed += sum(x == y for x, y in pairs)
        totals = {}
        for k in range(max(0, a + b - n), min(a, b) + 1):
            ways = comb(a, k) * comb(n - a, b - k)
            matches = n - a - b + 2 * k
            for previous, count in counts.items():
                s = previous + matches
                totals[s] = totals.get(s, 0) + ways * count
        counts = totals
    return sum(v for k, v in counts.items() if k >= observed) / sum(counts.values())


def _conditional(xs, own, ys, same):
    groups = ([], [])
    for x, z, y in zip(xs, own, ys):
        groups[z].append((x if same else not x, y))
    return _tail(groups)


def _fit(xs, ys):
    positive = sum(xs)
    n = (PAIRS - positive, positive)
    hits = (sum(y for x, y in zip(xs, ys) if not x), sum(y for x, y in zip(xs, ys) if x))
    return tuple((hits[i] + 1) / (n[i] + 2) for i in (0, 1)), n, hits


def _estimate(xs, ys):
    """Return two Laplace-smoothed probabilities and the leave-one-pair-out loss."""
    model, n, hits = _fit(xs, ys)
    # The held-out observation is removed from its own bin.
    loss = sum(((hits[x] - y + 1) / (n[x] + 1) - y) ** 2 for x, y in zip(xs, ys))
    return model, loss / PAIRS


def _balanced(values):
    return MIN_SIDE <= sum(values) <= PAIRS - MIN_SIDE


@dataclass(frozen=True)
class _Goal:
    at: int
    source: str
    target: str
    same: bool
    model: tuple
    baseline: tuple

    def labels(self):
        return dict(source=self.source, target=self.target, direction="same" if self.same else "opposite")

    def review(self, now, later):
        xs, own, ys = now[self.source], now[self.target], later[self.target]
        hits = sum((x == y) == self.same for x, y in zip(xs, ys))
        loss = sum((self.model[x] - y) ** 2 for x, y in zip(xs, ys)) / PAIRS
        base = sum((self.baseline[z] - y) ** 2 for z, y in zip(own, ys)) / PAIRS
        gain = base - loss
        p = _conditional(xs, own, ys, self.same)
        if not _balanced(xs) or not _balanced(ys):
            verdict = "inconclusive"
        elif hits >= HITS and gain >= GAIN and p <= 0.05:
            verdict = "supported"
        elif hits < 20 or gain <= 0:
            verdict = "rejected"
        else:
            verdict = "inconclusive"
        return dict(action="review", at=self.at + BATCH, asked_at=self.at, **self.labels(),
                    pairs=PAIRS, hits=hits, source_true=sum(xs), target_true=sum(ys),
                    review_p=p, brier=loss, baseline_brier=base,
                    gain=gain, verdict=verdict)


def _select(at, now, later, retired):
    """Screen the entire directed family, including both signs and all possible looks."""
    names = sorted(now)
    comparisons = len(names) * (len(names) - 1) * 2 * LOOKS
    best = None
    for source, target in permutations(names, 2):
        if (source, target) in retired:
            continue
        xs, own, ys = now[source], now[target], later[target]
        if not _balanced(xs) or not _balanced(ys):
            continue
        equal = sum(x == y for x, y in zip(xs, ys))
        hits = max(equal, PAIRS - equal)
        if hits < HITS:
            continue
        same = equal >= HITS
        adjusted = comparisons * _conditional(xs, own, ys, same)
        if adjusted > 0.05:
            continue
        model, loss = _estimate(xs, ys)
        baseline, base = _estimate(own, ys)
        gain = base - loss
        if gain < GAIN or (model[1] > model[0]) != same:
            continue
        rank = (-round(gain, 12), adjusted, source, target)
        if best is None or rank < best[0]:
            best = rank, _Goal(at, source, target, same, model, baseline), hits, gain, adjusted
    if best is None:
        return None, None
    _, chosen, hits, gain, adjusted = best
    verb = "match" if chosen.same else "differ from"
    question = (f"Will {chosen.source} now {verb} {chosen.target} next in at least {HITS} of "
                f"{PAIRS} new pairs and beat {chosen.target}'s own history by {GAIN} Brier points?")
    ask = dict(action="ask", at=at, **chosen.labels(), question=question, review_at=at + BATCH,
               pairs=PAIRS, hits=hits, comparisons=comparisons, adjusted_p=adjusted, loo_gain=gain,
               threshold=HITS, min_gain=GAIN, min_per_value=MIN_SIDE, max_review_p=0.05,
               p_next_true=list(chosen.model), baseline_p_next_true=list(chosen.baseline))
    return chosen, ask


class Goals:
    """One bounded in-memory episode. A boundary can emit a review followed by a new ask."""

    def __init__(self, *, progress=False, cost=None):
        if type(progress) is not bool or (not progress and cost is not None):
            raise ValueError("Use a boolean progress flag and supply cost only with progress=true")
        self._policy = None
        if progress:
            from .progress import Progress
            self._policy = Progress(GAIN if cost is None else cost)
        self._events = {}
        self._batch = []
        self._retired = set()
        self._pending = None

    @property
    def seen(self):
        return len(self._events)

    @property
    def status(self):
        if self.seen == LIMIT:
            return "complete"
        if self.seen < (3 * BATCH if self._policy else BATCH):
            return "learning"
        return "waiting" if self._pending else "quiet"

    @property
    def profile(self):
        """Scores from the most recent complete progress batch, in field order."""
        return [row.copy() for row in self._policy.profile] if self._policy else []

    def feed(self, event):
        if not _record(self._events, event):
            return []
        self._batch.append(self._events[event["id"]])
        if len(self._batch) < BATCH:
            return []
        rows, self._batch = self._batch, []
        now = {k: [r[k] for r in rows[::2]] for k in rows[0]}
        later = {k: [r[k] for r in rows[1::2]] for k in rows[0]}
        updates = []
        if self._pending:
            updates.append(self._pending.review(now, later))
            self._pending = None
        if self._policy or self.seen < LIMIT:
            choose = self._policy.select if self._policy else _select
            self._pending, ask = choose(self.seen, now, later, self._retired)
            if ask:
                self._retired.add((ask["source"], ask["target"]))
                updates.append(ask)
        return updates


def goals(events, *, progress=False, cost=None):
    """Replay a complete ordered prefix, retaining all updates in order."""
    if not isinstance(events, list) or len(events) > LIMIT:
        raise ValueError("Supply an array of at most 512 events")
    session = Goals(progress=progress, cost=cost)
    updates = [update for event in events for update in session.feed(event)]
    result = dict(seen=session.seen, status=session.status, updates=updates)
    if progress:
        result.update(profile=session.profile, cost=GAIN if cost is None else cost)
    return result


def request(stream, *, progress=False, cost=None):
    limit = 1024 * 1024
    data = _decode(getattr(stream, "buffer", stream).read(limit + 1), limit)
    if not isinstance(data, dict) or "events" not in data or set(data) - {"events", "progress", "cost"}:
        raise ValueError("Supply events and optional progress and cost")
    if ("cost" in data and data["cost"] is None) or ("cost" in data and cost is not None):
        raise ValueError("Supply one numeric cost")
    if progress and "progress" in data:
        raise ValueError("Choose progress in JSON or on the command line only once")
    return goals(data["events"], progress=data.get("progress", progress), cost=data.get("cost", cost))


def listen(stream, *, progress=False, cost=None):
    """Flush each decision without waiting for the next line or EOF."""
    source = getattr(stream, "buffer", stream)
    session = Goals(progress=progress, cost=cost)
    for _ in range(LIMIT):
        line = source.readline(16385)
        if not line:
            return
        yield from session.feed(_decode(line, 16384))


def simulated(scenario):
    """Simulated consecutive jobs. The first 64 are identical in stable and switch."""
    if scenario not in ("switch", "stable", "noise"):
        raise ValueError("Choose switch, stable or noise")
    rng = Random(27)
    events = []
    for i in range(3 * BATCH):
        facts = {k: rng.random() < 0.5 for k in ("cache_warm", "fast", "backlog", "on_time")}
        if i and scenario != "noise":
            previous = events[-1]["facts"]
            if i < BATCH or scenario == "stable":
                facts["fast"] = previous["cache_warm"] != (i % BATCH in (7, 37))
            else:
                facts["on_time"] = previous["backlog"] == (i % BATCH in (15, 49))
        events.append(dict(id=f"job_{i + 1}", facts=facts))
    return events
