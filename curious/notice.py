"""Find one testable association in categorical observations. No I/O in notice()."""

from dataclasses import dataclass
from itertools import combinations
import json
from math import comb

from .inquiry import _unique

MIN_GROUP = 20
MAX_ROWS = 4096
MAX_LEVELS = 12
MAX_BYTES = 2 * 1024 * 1024
MIN_GAP = 0.10
ALPHA = 0.05


def _label(value):
    return (isinstance(value, str) and 1 <= len(value) <= 64 and value.strip() == value
            and all(c.isalnum() or c in " ._-" for c in value))


def _validate(rows, fields=None):
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        raise ValueError("Supply at most 4096 records per batch")
    for row in rows:
        if not isinstance(row, dict) or not 2 <= len(row) <= 16:
            raise ValueError("Supply records with 2–16 fields")
        if fields is None:
            if not all(map(_label, row)):
                raise ValueError("Use short categorical field names")
            fields = sorted(row)
        if row.keys() != set(fields) or not all(map(_label, row.values())):
            raise ValueError("Use consistent fields and short string categories in both batches")
    return fields


@dataclass(frozen=True)
class _Group:
    field: str
    value: str
    equals: bool = True

    def matches(self, row):
        return (row[self.field] == self.value) == self.equals

    def label(self):
        return f"{self.field}{'=' if self.equals else '!='}{self.value}"

    def record(self):
        return dict(field=self.field, value=self.value, equals=self.equals)


def _splits(rows, fields):
    """Group equivalent splits, including reversed codings. Use bits for row sets."""
    partitions = {}
    counts = []
    full = (1 << len(rows)) - 1
    for field in fields:
        levels = sorted({row[field] for row in rows})
        if not 2 <= len(levels) <= MAX_LEVELS:
            continue
        count = 0
        for value in levels[-1:] if len(levels) == 2 else levels:
            mask = sum(1 << i for i, row in enumerate(rows) if row[field] == value)
            if min(mask.bit_count(), len(rows) - mask.bit_count()) < MIN_GROUP:
                continue
            count += 1
            direct = full ^ mask not in partitions
            key = mask if direct else full ^ mask
            partitions.setdefault(key, []).append(_Group(field, value, direct))
        counts.append(count)
    # Count even the comparisons removed after observing perfect aliases.
    trials = sum(a * b for a, b in combinations(counts, 2))
    return partitions, trials


def _fisher(n, a, b, hits):
    """Double the smaller inclusive hypergeometric tail, capped at one."""
    if hits * n < a * b:
        hits, b = a - hits, n - b
    term = comb(b, hits) * comb(n - b, a - hits)
    observed = tail = term
    for k in range(hits, min(a, b)):
        term = term * (b - k) * (a - k) // ((k + 1) * (n - a - b + k + 1))
        tail += term
    # Two tails can differ for skew margins. Compute the other one by subtraction.
    total = comb(n, a)
    # Report an upper bound for extremely small tails even on float underflow.
    return max(1e-300, min(1.0, 2 * min(tail, total - tail + observed) / total))


def _rates(n, a, b, hits):
    return dict(match=[hits, a], other=[b - hits, n - a],
                gap=(n * hits - a * b) / (a * (n - a)),
                p_two_sided=_fisher(n, a, b, hits))


def _choose(rows, fields):
    """Rank once on discovery data. Never fall through to another hypothesis."""
    partitions, trials = _splits(rows, fields)
    n = len(rows)
    best = None
    for (x, left), (y, right) in combinations(partitions.items(), 2):
        if {g.field for g in left}.intersection(g.field for g in right):
            continue
        a, b, hits = x.bit_count(), y.bit_count(), (x & y).bit_count()
        # Squared phi is symmetric in the two binary splits.
        score = (n * hits - a * b) ** 2 / (a * b * (n - a) * (n - b))
        if best is None or score > best[0]:
            # Prefer a group with competing explanations, then the orientation
            # with the larger absolute rate gap. Neither uses the holdout.
            if (len(right) > len(left) or
                    len(right) == len(left) and b * (n - b) < a * (n - a)):
                left, right, a, b = right, left, b, a
            best = score, left, right[0], a, b, hits
    if best is None:
        return None
    _, groups, target, a, b, hits = best
    stats = _rates(n, a, b, hits)
    stats["comparisons"] = trials
    stats["adjusted_p"] = min(1.0, stats["p_two_sided"] * trials)
    if stats["adjusted_p"] > ALPHA or abs(stats["gap"]) < MIN_GAP:
        return None
    return groups[:2], target, stats


def _proposal(groups, target, stats):
    first = groups[0].label()
    direction = "higher" if stats["gap"] > 0 else "lower"
    if len(groups) == 2:
        other = groups[1].label()
        question = (f"When {first} and {other} disagree, which group has the "
                    f"{direction} rate of {target.label()}?")
        check = f"Compare records matching only {first} with records matching only {other}."
    else:
        question = f"Is the rate of {target.label()} still {direction} for {first} than for other records?"
        check = f"Compare fresh records matching {first} with the rest."
    return dict(question=question, check=check, target=target.record(),
                groups=[g.record() for g in groups], discovery=stats)


def _review(rows, holdout, groups, target, stats):
    if rows == holdout:
        return dict(verdict="insufficient", reason="identical_batches")
    for field in [target.field, *(g.field for g in groups)]:
        if {r[field] for r in holdout} - {r[field] for r in rows}:
            return dict(verdict="insufficient", reason="new_categories")
    # In a tie, only cases where the two predictions diverge can decide between them.
    tied = len(groups) == 2
    samples = []
    for row in holdout:
        match = groups[0].matches(row)
        if tied and match == groups[1].matches(row):
            continue
        samples.append((match, target.matches(row)))
    n = len(samples)
    a = sum(x for x, _ in samples)
    b = sum(y for _, y in samples)
    hits = sum(x and y for x, y in samples)
    counts = dict(match=[hits, a], other=[b - hits, n - a])
    if min(a, n - a) < MIN_GROUP:
        return dict(verdict="insufficient", reason="small_groups", review=counts)
    review = _rates(n, a, b, hits)
    clear = abs(review["gap"]) >= MIN_GAP and review["p_two_sided"] <= ALPHA
    same = stats["gap"] * review["gap"] > 0
    if tied:
        if not clear:
            return dict(verdict="insufficient", reason="unresolved", review=review)
        return dict(verdict="distinguished", favored=groups[0 if same else 1].record(), review=review)
    return dict(verdict="repeated" if clear and same else "not_repeated", review=review)


def notice(rows, holdout=None):
    """Use discovery rows alone to ask one question. Optionally review it once."""
    fields = _validate(rows)
    if holdout is not None:
        _validate(holdout, fields)
    if len(rows) < 2 * MIN_GROUP:
        return dict(action="stop", reason="too_few_records")
    choice = _choose(rows, fields)
    if not choice:
        return dict(action="stop", reason="no_clear_pattern")
    proposal = _proposal(*choice)
    if holdout is None:
        return dict(action="ask", **proposal)
    return dict(action="review", **proposal, **_review(rows, holdout, *choice))


def request(stream):
    raw = getattr(stream, "buffer", stream).read(MAX_BYTES + 1)
    if isinstance(raw, str):
        raw = raw.encode("utf8")
    if len(raw) > MAX_BYTES:
        raise ValueError("Limit the input to 2 MiB")
    args = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique)
    if (not isinstance(args, dict) or set(args) not in ({"rows"}, {"rows", "holdout"})
            or "holdout" in args and args["holdout"] is None):
        raise ValueError("Supply rows and an optional holdout as arrays")
    return notice(**args)


def demo():
    """Simulated orders. The first batch cannot separate packaging from carrier."""
    early, later = [], []
    for carrier, original, delayed in (("A", "bag", 2), ("B", "box", 16)):
        for package in ("bag", "box"):
            for i in range(20):
                outcome = "yes" if i < delayed else "no"
                early.append(dict(carrier=carrier, package=original, delayed=outcome))
                later.append(dict(carrier=carrier, package=package, delayed=outcome))
    return dict(simulated=True, early=len(early), later=len(later), **notice(early, later))
