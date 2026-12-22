"""Investigate strict Simpson reversals in a table of binary outcomes."""

import csv
from fractions import Fraction
from io import StringIO

_COLUMNS = {"variant", "group", "successes", "trials"}
_Counts = tuple[int, int]


def _parse(text: str) -> dict[str, dict[str, _Counts]]:
    if not isinstance(text, str) or len(text.encode("utf-8")) > 1_048_576:
        raise ValueError("Expected CSV text up to 1 MiB.")
    table: dict[str, dict[str, _Counts]] = {}
    groups = set()
    rows = csv.reader(StringIO(text.removeprefix("\ufeff"), newline=""), strict=True)
    try:
        header = [c.strip() for c in next((row for row in rows if row), [])]
        if len(header) != 4 or set(header) != _COLUMNS:
            raise ValueError("Expected CSV columns variant,group,successes,trials.")
        for row in rows:
            if not row:
                continue
            if len(row) != 4:
                raise ValueError(f"Expected four fields on line {rows.line_num}.")
            values = dict(zip(header, (value.strip() for value in row)))
            variant, group = values["variant"], values["group"]
            if any(not (1 <= len(s) <= 80 and s.isprintable()) for s in (variant, group)):
                raise ValueError(f"Invalid label on line {rows.line_num} (1–80 printable characters).")
            raw = values["successes"], values["trials"]
            if any(len(s) > 12 or not s.isascii() or not s.isdigit() for s in raw):
                raise ValueError(f"Counts must have 1–12 decimal digits on line {rows.line_num}.")
            wins, trials = map(int, raw)
            if trials == 0 or wins > trials:
                raise ValueError(f"Expected 0 ≤ successes ≤ trials and trials > 0 on line {rows.line_num}.")
            cells = table.setdefault(variant, {})
            groups.add(group)
            if len(table) > 32 or len(groups) > 64:
                raise ValueError("At most 32 variants and 64 groups are supported.")
            if group in cells:
                raise ValueError(f"Duplicate variant and group on line {rows.line_num}.")
            cells[group] = wins, trials
    except csv.Error as exc:
        raise ValueError(f"Malformed CSV near line {rows.line_num}.") from exc
    if not table:
        raise ValueError("Expected at least one data row.")
    return table


def _pool(cells: list[_Counts]) -> Fraction:
    return Fraction(sum(wins for wins, _ in cells), sum(trials for _, trials in cells))


def _percent(rate: Fraction) -> str:
    return f"{float(100 * rate):.2f}".rstrip("0").rstrip(".") + "%"


def _lead(a: str, x: Fraction, b: str, y: Fraction) -> str:
    first, second = _percent(x), _percent(y)
    if first == second:
        return f"{a} leads {b} by less than 0.01 percentage points"
    return f"{a} {first} > {b} {second}"


def discover(text: str, source: str) -> list[dict]:
    """Test the unique pooled winner against each challenger on common support.

    Require at least two shared groups, a strict pooled lead on those groups
    and a strict loss in each one. Exact fractions drive every comparison.
    """
    if not isinstance(source, str):
        raise ValueError("Expected a source label.")
    table = _parse(text)
    rates = {name: _pool(list(cells.values())) for name, cells in table.items()}
    top = max(rates.values())
    winners = [name for name, rate in rates.items() if rate == top]
    if len(winners) != 1:
        return []
    winner = winners[0]
    findings = []
    for rival in sorted(table.keys() - {winner}):
        groups = sorted(table[winner].keys() & table[rival].keys())
        if len(groups) < 2:
            continue
        a = [table[winner][g] for g in groups]
        b = [table[rival][g] for g in groups]
        pooled_a, pooled_b = _pool(a), _pool(b)
        if pooled_a <= pooled_b:
            continue
        pairs = [(Fraction(*x), Fraction(*y)) for x, y in zip(a, b)]
        if any(x >= y for x, y in pairs):
            continue
        n = len(groups)
        equal_a = sum(x for x, _ in pairs) / n
        equal_b = sum(y for _, y in pairs) / n
        pooled = _lead(winner, pooled_a, rival, pooled_b)
        equal = _lead(rival, equal_b, winner, equal_a)
        by_group = " · ".join(
            f"{group} — {_lead(rival, y, winner, x)}"
            for group, (x, y) in zip(groups, pairs)
        )
        findings.append({
            "kind": "reversal",
            "counts": {
                variant: {group: {"successes": table[variant][group][0],
                                  "trials": table[variant][group][1]} for group in groups}
                for variant in (winner, rival)
            },
            "status": "counterexample",
            "source": source,
            "question": f"Does {winner} still lead when each group counts equally?",
            "observation": f"{winner} ranks first overall. Across {n} shared groups, {pooled}.",
            "prediction": f"{winner} will beat {rival} when each group has the same weight.",
            "evidence": f"{rival} wins all {n} shared groups. Equal weights flip the result. {equal}.",
            "next": "Which group mix matches the people who will use this? Recalculate with those weights.",
            "steps": [
                {"label": "Pool trials", "detail": f"Across {n} shared groups, {pooled}."},
                {"label": "Compare groups", "detail": by_group},
                {"label": "Weight equally", "detail": f"Mean of the {n} group rates, {equal}."},
            ],
        })
    return findings
