"""Choose one improving prediction. Never ask the host to score its own progress."""

from collections import deque
from dataclasses import dataclass
from itertools import permutations
from math import fsum
from random import Random

from .goals import BATCH, HITS, PAIRS, _balanced, _conditional, _fit
from .watch import LIMIT


def _error(model, xs, ys):
    return fsum((model[x] - y) ** 2 for x, y in zip(xs, ys)) / PAIRS


@dataclass(frozen=True)
class _Bet:
    source: str
    target: str
    old: tuple
    new: tuple
    baseline: tuple
    at: int
    cost: float

    def score(self, now, later):
        x, z, y = now[self.source], now[self.target], later[self.target]
        same = self.new[1] > self.new[0]
        old = _error(self.old, x, y)
        new = _error(self.new, x, y)
        base = _error(self.baseline, z, y)
        progress, gain = old - new, base - new
        hits = sum((a == b) == same for a, b in zip(x, y))
        # Direction is fixed by the previous training batch. Include both
        # signs in the family anyway, conservatively matching ordinary goals.
        p = _conditional(x, z, y, same) if hits >= HITS else None
        return dict(source=self.source, target=self.target, direction="same" if same else "opposite",
                    hits=hits, pairs=PAIRS, balanced=_balanced(x) and _balanced(y),
                    old_brier=old, brier=new, baseline_brier=base, progress=progress,
                    gain=gain, score=min(progress, gain), conditional_p=p)

    def ask(self, row, comparisons):
        verb = "match" if row["direction"] == "same" else "differ from"
        question = (f"Will {self.source} now {verb} {self.target} next in at least {HITS} of {PAIRS} "
                    f"new pairs and beat both older and own-state forecasts by {self.cost} Brier points?")
        return dict(row, action="ask", at=self.at, question=question, review_at=self.at + BATCH,
                    threshold=HITS, min_gain=self.cost, comparisons=comparisons,
                    old_p_next_true=list(self.old), p_next_true=list(self.new),
                    baseline_p_next_true=list(self.baseline))

    def review(self, now, later):
        row = self.score(now, later)
        if not row["balanced"]:
            verdict = "inconclusive"
        elif row["hits"] >= HITS and row["score"] >= self.cost and row["conditional_p"] <= 0.05:
            verdict = "supported"
        elif row["hits"] < 20 or row["score"] <= 0:
            verdict = "rejected"
        else:
            verdict = "inconclusive"
        return dict(row, action="review", at=self.at + BATCH, asked_at=self.at,
                    verdict=verdict, min_gain=self.cost)


class Progress:
    """Compare two equal-sized windows on a third, then review on a fourth."""

    def __init__(self, cost, *, limit=LIMIT):
        if type(cost) not in (int, float) or not 0.01 <= cost <= 1:
            raise ValueError("Use a numeric cost from 0.01 to 1 Brier points")
        self.cost = cost
        self.limit = limit
        self.profile = []
        self._history = deque(maxlen=2)

    def select(self, at, now, later, retired, *, allow=None):
        if len(self._history) < 2:
            self._history.append((now, later))
            return None, None
        (early, first), (recent, second) = self._history
        self._history.append((now, later))
        names = sorted(now)
        comparisons = len(names) * (len(names) - 1) * 2 * (self.limit // BATCH - 3)
        baseline = {k: _fit(recent[k], second[k])[0] for k in names}
        self.profile = []
        best = None
        for source, target in permutations(names, 2):
            old = _fit(early[source], first[target])[0]
            new = _fit(recent[source], second[target])[0]
            bet = _Bet(source, target, old, new, baseline[target], at, self.cost)
            row = bet.score(now, later)
            self.profile.append(row)
            p = row["conditional_p"]
            row["adjusted_p"] = min(1.0, p * comparisons) if p is not None else None
            if at == self.limit:
                row["reason"] = "complete"
            elif (source, target) in retired:
                row["reason"] = "retired"
            elif (not row["balanced"] or not _balanced(early[source]) or not _balanced(recent[source])
                  or not _balanced(first[target]) or not _balanced(second[target]) or new[0] == new[1]
                  or p is None or row["adjusted_p"] > 0.05):
                row["reason"] = "weak"
            elif row["score"] < self.cost:
                row["reason"] = "below_cost"
            elif allow is not None and not allow(row, recent[source], second[target]):
                row["reason"] = "retired"
            else:
                row["reason"] = "outscored"
                rank = (-round(row["score"], 12), p, source, target)
                if best is None or rank < best[0]:
                    best = rank, bet, row
        if best is None:
            return None, None
        _, bet, row = best
        row["reason"] = "selected"
        return bet, bet.ask(row, comparisons)


def simulated(scenario="shift"):
    """The same later jobs with different initial familiarity, or pure noise."""
    if scenario not in ("shift", "familiar", "stable", "noise"):
        raise ValueError("With --progress choose shift, familiar, stable or noise")
    rng = Random(28)
    events = []
    for i in range(5 * BATCH):
        facts = {k: rng.random() < 0.5 for k in ("cache_warm", "fast", "backlog", "on_time", "remote", "retry")}
        if i and scenario != "noise":
            previous = events[-1]["facts"]
            facts["fast"] = previous["cache_warm"]
            if i >= BATCH or scenario in ("stable", "familiar"):
                facts["on_time"] = previous["backlog"] == (i % BATCH in (9, 41))
            if i >= 2 * BATCH or scenario == "stable":
                facts["retry"] = previous["remote"] != (i % BATCH in (13, 53))
        events.append(dict(id=f"job_{i + 1}", facts=facts))
    return events
