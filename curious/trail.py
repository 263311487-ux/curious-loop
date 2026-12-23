"""Keep two missing comparisons open across authorized turns. Pure replay."""

import json

from . import drive, gap
from .inquiry import _unique

LIMIT = 2 * 1024 * 1024
MAX_TURNS = 64


def _normalize(turns):
    """Validate before deduplication, even when a bad value compares equal to True."""
    if not isinstance(turns, list) or len(turns) > MAX_TURNS:
        raise ValueError("Supply up to 64 turns")
    history, seen, dismissed = [], {}, set()
    total = 0
    for turn in turns:
        if not isinstance(turn, dict) or set(turn) not in ({"records"}, {"dismiss"}):
            raise ValueError("Each turn needs exactly records or dismiss")
        if "dismiss" in turn:
            target = drive._name(turn["dismiss"])
            if not seen or target not in next(iter(seen.values()))["results"]:
                raise ValueError("Dismiss a known result by name")
            history.append(turn if target not in dismissed else {"records": []})
            dismissed.add(target)
            continue
        records = turn["records"]
        if not isinstance(records, list) or total + len(records) > 512:
            raise ValueError("Supply arrays totaling at most 512 records, including repeats")
        total += len(records)
        fresh = []
        for row in records:
            gap._validate([row])
            key = row["id"]
            if key in seen:
                if row != seen[key]:
                    raise ValueError("An observation changed under the same ID")
                continue
            fresh.append(row)
            seen[key] = row
        history.append(dict(records=fresh))
    gap._validate(list(seen.values()))
    return history


def _review(rules, counts):
    # By construction the signed rules predict (1,0) on the first setting
    # and (0,1) on the reverse. Only new exact matches vote in this review.
    a, b = rules
    left, right = counts
    hits = [left[1] + right[0], left[0] + right[1],
            left[0] + right[0], left[1] + right[1]]
    best = max(hits)
    odds = (1 - drive.ERROR) / drive.ERROR
    peak = 1 / sum(odds ** (n - best) for n in hits)
    if hits.count(best) > 1:
        return dict(leader=None, model=None, weight=None)
    index = hits.index(best)
    return dict(leader=[a, b, "both", "either"][index],
                model=["first", "second", "and", "or"][index], weight=round(peak, 8))


class _Comparison:
    def __init__(self, proposal, at):
        self.opened = at
        self.target = proposal["target"]
        self.gain = proposal["gain_bits"]
        self.rules = [r["rule"] for r in proposal["contrast"]]
        x = proposal["conditions"]
        self.settings = [x, gap._reverse(x, proposal["contrast"])]
        self.counts = [[0, 0], [0, 0]]
        self.stage = "ask"

    def observe(self, records):
        if self.stage == "review":
            return False
        before = self.stage
        for row in records:
            for x, count in zip(self.settings, self.counts):
                if row["conditions"] == x:
                    count[int(row["results"][self.target])] += 1
        self.stage = ("ask", "follow", "review")[sum(any(c) for c in self.counts)]
        return self.stage != before

    def status(self):
        state = dict(target=self.target, opened=self.opened, rules=self.rules,
                     comparisons=[dict(conditions=x, false=c[0], true=c[1])
                                  for x, c in zip(self.settings, self.counts)])
        if self.stage == "review":
            return state | _review(self.rules, self.counts)
        x = self.settings[int(any(self.counts[0]))]
        settings = ", ".join(f"{k}={str(v).lower()}" for k, v in x.items())
        return state | dict(conditions=x, question=f"Will {self.target} be true when {settings}?")


def _replay(history):
    seen, comparisons, dismissed = [], {}, set()
    update = dict(action="quiet", at=0)
    for at, turn in enumerate(history, 1):
        update = dict(action="quiet", at=at)
        if "dismiss" in turn:
            target = turn["dismiss"]
            dismissed.add(target)
            comparisons.pop(target, None)
            update.update(action="dismissed", target=target)
            continue
        fresh = turn["records"]
        if not fresh:
            continue
        progressed = [c for c in comparisons.values() if c.observe(fresh)]
        seen.extend(fresh)
        remaining = sorted(seen[0]["results"].keys() - comparisons.keys() - dismissed)
        if remaining:
            choices, _ = gap._choices(seen, remaining, paired=True)
            for _, proposal in choices:
                item = _Comparison(proposal, at)
                comparisons[item.target] = item
                progressed.append(item)
        if progressed:
            # Summarize simultaneous changes in the map, but interrupt at most once.
            priority = {"review": 0, "follow": 1, "ask": 2}
            chosen = min(progressed, key=lambda c: (priority[c.stage], c.opened, -c.gain, c.target))
            update.update(action=chosen.stage, **chosen.status())
    return update | dict(map=[dict(stage=c.stage, **c.status()) for c in comparisons.values()],
                         dismissed=sorted(dismissed), records=len(seen))


def trail(turns):
    """Return just the last notification and the current map. No I/O or experiments."""
    return _replay(_normalize(turns))


def read(stream):
    raw = getattr(stream, "buffer", stream).read(LIMIT + 1)
    if isinstance(raw, str):
        raw = raw.encode("utf8")
    if len(raw) > LIMIT:
        raise ValueError("Limit the input to 2 MiB")
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique)


def request(stream):
    data = read(stream)
    if not isinstance(data, dict) or set(data) != {"turns"}:
        raise ValueError("Supply only turns")
    return trail(data["turns"])


def demo():
    """Four possible observations and one dismissal. Each step sees only its prefix."""
    def build(i, cache, batch, fast):
        return dict(id=f"build_{i}", conditions=dict(cache=cache, batch=batch), results=dict(fast=fast))

    first = dict(records=[build(i, v, v, v) for i, v in enumerate([False, True] * 8)])
    paths = {}
    for path in ("10", "01", "11", "00", "dismiss"):
        middle = dict(records=[first["records"][-1], build(16, True, True, True)])
        if path == "dismiss":
            middle = dict(dismiss="fast")
        a, b = "10" if path == "dismiss" else path
        turns = [first, middle, dict(records=[build(17, True, False, a == "1")]),
                 dict(records=[build(18, False, True, b == "1")])]
        paths[path] = [trail(turns[:i]) for i in range(1, 5)]
    return paths
