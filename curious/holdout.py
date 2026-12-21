"""Validate a small numeric table and check a prediction against its rows.

``inspect_table`` exposes only column names, group labels, and row count so a
caller can ask for a prediction without revealing measurement values.
``check`` evaluates that prediction with exact arithmetic means.
"""

from collections import Counter
import csv
from fractions import Fraction
from io import StringIO
import re

_MAX_BYTES = 1_048_576
_MAX_ROWS = 10_000
_MAX_COLUMNS = 16
_MAX_GROUPS = 64
_MAX_LABEL_LENGTH = 80
_NUMBER = re.compile(r"[+-]?([0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE]([+-]?[0-9]{1,3}))?")


def _label(value: str) -> bool:
    return 1 <= len(value) <= _MAX_LABEL_LENGTH and value.isprintable()


def _number(value: str, line: int) -> Fraction:
    # Up to 30 digits plus sign, decimal point and a signed E±ddd suffix.
    match = _NUMBER.fullmatch(value) if len(value) <= 37 else None
    if not match:
        raise ValueError(f"Expected a finite decimal number on line {line}.")

    mantissa, exponent_text = match.groups()
    if len(mantissa.replace(".", "")) > 30:
        raise ValueError(f"Numeric values may have at most 30 digits on line {line}.")
    exponent = int(exponent_text or 0)
    if abs(exponent) > 18:
        raise ValueError(f"Numeric exponents must be between -18 and 18 on line {line}.")
    decimal_places = len(mantissa.partition(".")[2]) - exponent
    if decimal_places > 18:
        raise ValueError(f"Numeric scale may have at most 18 decimal places on line {line}.")
    return Fraction(value)


def _parse(text: str) -> tuple[list[str], Counter[str], dict[str, dict[str, Fraction]]]:
    if not isinstance(text, str) or len(text) > _MAX_BYTES or len(text.encode()) > _MAX_BYTES:
        raise ValueError("Expected UTF-8 CSV text up to 1 MiB.")
    counts: Counter[str] = Counter()
    totals: dict[str, dict[str, Fraction]] = {}
    rows = csv.reader(StringIO(text.removeprefix("\ufeff"), newline=""), strict=True)
    try:
        header = [cell.strip(" ") for cell in next((row for row in rows if row), [])]
        if len(header) < 2 or header.count("group") != 1:
            raise ValueError("Expected a group column and at least one numeric column.")
        if len(header) > _MAX_COLUMNS + 1:
            raise ValueError(f"At most {_MAX_COLUMNS} numeric columns are supported.")
        if len(set(header)) != len(header):
            raise ValueError("Column names must be unique after trimming spaces.")
        if any(not _label(name) for name in header):
            raise ValueError("Column names must be 1–80 printable characters.")

        columns = [name for name in header if name != "group"]
        row_count = 0
        group_index = header.index("group")
        for row in rows:
            if not row:
                continue
            row_count += 1
            if row_count > _MAX_ROWS:
                raise ValueError(f"At most {_MAX_ROWS} data rows are supported.")
            if len(row) != len(header):
                raise ValueError(f"Expected {len(header)} fields on line {rows.line_num}.")
            group = row.pop(group_index).strip(" ")
            if not _label(group):
                raise ValueError(f"Group names must be 1–80 printable characters on line {rows.line_num}.")
            counts[group] += 1
            if len(counts) > _MAX_GROUPS:
                raise ValueError(f"At most {_MAX_GROUPS} groups are supported.")
            cells = totals.setdefault(group, {})
            for metric, value in zip(columns, row):
                cells[metric] = cells.get(metric, 0) + _number(value.strip(" "), rows.line_num)
    except csv.Error as exc:
        raise ValueError(f"Malformed CSV near line {rows.line_num}.") from exc

    if len(counts) < 2:
        raise ValueError("Expected at least two groups.")
    if min(counts.values()) < 2:
        raise ValueError("Each group must have at least two observations.")
    return columns, counts, totals


class Table:
    """Validated local aggregates shared by multiple checks on one sample."""

    def __init__(self, text: str):
        self.columns, self.counts, self.totals = _parse(text)

    def schema(self) -> dict:
        return {"columns": list(self.columns), "groups": sorted(self.counts),
                "rows": sum(self.counts.values())}


def inspect_table(text: str) -> dict:
    """Return metric names in header order, sorted group labels and row count.

    Accept UTF-8 CSV up to 1 MiB with a group column and 1–16 numeric columns.
    Every group needs two or more rows. Limit input to 64 groups and 10,000
    data rows. Column names and group labels must be 1–80 printable characters.
    Decimal cells may contain up to 30 digits, an optional exponent from -18
    to 18, and at most 18 decimal places after applying the exponent.
    """
    return Table(text).schema()


def _format(value: Fraction) -> str:
    """Render an exact mean as a bounded decimal when possible, otherwise a ratio."""
    if value.denominator == 1:
        return str(value.numerator)
    sign = "-" if value < 0 else ""
    whole, remainder = divmod(abs(value.numerator), value.denominator)
    digits = ""
    for _ in range(32):
        digit, remainder = divmod(10 * remainder, value.denominator)
        digits += str(digit)
        if not remainder:
            return f"{sign}{whole}.{digits}"
    return str(value)


def check(text: str | Table, test: dict) -> dict:
    """Check a strict mean comparison against held-out rows.

    A failed comparison, including an exact tie, is reported as a
    counterexample. This descriptive check makes no causal or significance
    claim.
    """
    required = {"metric", "left", "right", "relation"}
    if not isinstance(test, dict) or set(test) != required:
        raise ValueError("Test must contain exactly metric, left, right, and relation.")
    if any(not isinstance(test[key], str) for key in required):
        raise ValueError("Test fields must be strings.")
    metric, left, right, relation = test["metric"], test["left"], test["right"], test["relation"]
    if left == right:
        raise ValueError("Test groups must be distinct.")
    if relation not in ("gt", "lt"):
        raise ValueError("Test relation must be 'gt' or 'lt'.")
    table = text if isinstance(text, Table) else Table(text)
    counts, totals = table.counts, table.totals
    if metric not in table.columns:
        raise ValueError("Test metric must name a numeric column.")
    if left not in counts or right not in counts:
        raise ValueError("Test groups must both appear in the table.")

    x = totals[left][metric] / counts[left]
    y = totals[right][metric] / counts[right]
    observed = ">" if x > y else "<" if x < y else "="
    predicted = ">" if relation == "gt" else "<"
    comparison = f"{left} {_format(x)} {observed} {right} {_format(y)}"
    verdict = "The prediction held." if observed == predicted else "The prediction failed."
    if x == y:
        verdict = "A tie fails a strict prediction."
    return {
        "status": "measured" if observed == predicted else "counterexample",
        "evidence": f"Held-out means for {metric} — {comparison}. {verdict}",
        "steps": [
            {"label": "Prediction", "detail": f"Mean {metric} for {left} {predicted} {right}."},
            {"label": "Count rows", "detail": f"{left} has {counts[left]} rows and {right} has {counts[right]}."},
            {"label": "Compare arithmetic means", "detail": comparison + (" (tie)." if x == y else ".")},
        ],
        "counts": {"left": counts[left], "right": counts[right]},
    }
