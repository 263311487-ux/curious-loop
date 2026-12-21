"""Reweight a saved reversal over the full simplex of common group mixes."""

from fractions import Fraction
import re


def _label(value, limit=80):
    return isinstance(value, str) and 0 < len(value) <= limit and value.isprintable() and bool(value.strip())


def _validate(table):
    if not isinstance(table, dict) or len(table) != 2:
        raise ValueError("Expected two variants in the reversal.")
    shared = None
    for variant, groups in table.items():
        if not _label(variant) or not isinstance(groups, dict) or not 2 <= len(groups) <= 64:
            raise ValueError("Expected 2–64 groups per named variant.")
        if shared is not None and groups.keys() != shared:
            raise ValueError("Both variants must cover the same groups in the receipt.")
        shared = groups.keys()
        for group, cell in groups.items():
            if not _label(group) or not isinstance(cell, dict):
                raise ValueError("Invalid group in the reversal.")
            wins, trials = cell.get("successes"), cell.get("trials")
            if (type(wins) is not int or type(trials) is not int
                    or not 0 <= wins <= trials < 10**12 or trials == 0):
                raise ValueError("Invalid success or trial count in the reversal.")


def _pool(cells):
    return Fraction(sum(cell["successes"] for cell in cells.values()),
                    sum(cell["trials"] for cell in cells.values()))


def _rate(cell):
    return Fraction(cell["successes"], cell["trials"])


def investigate(receipt: dict) -> dict | None:
    """Return one terminal experiment from a reversal, recomputing from counts alone.

    All weights are nonnegative, sum to one and apply to both variants. Thus
    the observed lead is a convex combination of group differences. The extreme
    values are attained by putting all weight on a single group.
    """
    if not isinstance(receipt, dict):
        raise ValueError("Expected a receipt object.")
    if receipt.get("kind") != "reversal":
        return None
    parent = receipt.get("id")
    source = receipt.get("source")
    if not isinstance(parent, str) or not re.fullmatch("[0-9a-f]{20}", parent):
        raise ValueError("Invalid reversal ID.")
    if receipt.get("status") != "counterexample" or not _label(source, 1024):
        raise ValueError("Expected a counterexample with a source label.")

    table = receipt.get("counts")
    _validate(table)
    pooled, leader = sorted(table, key=lambda name: _pool(table[name]), reverse=True)
    a, b = table[pooled], table[leader]
    gaps = {g: 100 * (_rate(b[g]) - _rate(a[g])) for g in sorted(a)}
    low, high = min(gaps.values()), max(gaps.values())
    if _pool(a) <= _pool(b) or low <= 0:
        raise ValueError("Counts do not demonstrate a strict pooled reversal.")

    smallest = min(cell["trials"] for groups in table.values() for cell in groups.values())
    spread = str(low) if low == high else f"{low} to {high}"
    unit = "percentage point" if low == high == 1 else "percentage points"
    details = " · ".join(
        f"{g}: {b[g]['successes']}/{b[g]['trials']} minus "
        f"{a[g]['successes']}/{a[g]['trials']} gives {gap} pp"
        for g, gap in gaps.items()
    )
    return {
        "kind": "mix-check", "status": "measured", "source": source, "parent": parent,
        "leader": leader, "bounds_pp": {"lower": str(low), "upper": str(high)},
        "observation": f"{pooled} wins pooled, but {leader} wins all {len(gaps)} shared groups.",
        "question": f"Could a different common workload mix put {pooled} back ahead?",
        "prediction": f"{leader} stays ahead unless a shared group favors {pooled} or ties.",
        "evidence": (f"No. {leader} leads {pooled} by {spread} {unit} for every common mix "
                     "of these observed group rates."),
        "steps": [
            {"label": "Compare observed rates", "detail": details},
            {"label": "Bound the gap",
             "detail": ("With identical nonnegative weights totaling one, the gap is a weighted "
                        "average. Its extremes occur on individual groups. A negative group gap "
                        "permits a reversal, and zero permits a tie.")},
            {"label": "Check sample sizes",
             "detail": (f"The smallest variant/group cell has n={smallest} trials. "
                        "Sampling uncertainty remains. These bounds describe observed rates only.")},
        ],
        "next": "Stop reweighting. Compare the variants on fresh matched tasks before deciding.",
    }
