"""Compare two cross-note selection rules on the same labeled synthetic pairs."""

import argparse
import json
from pathlib import Path
import re
import unicodedata

from curious import wander


CASES = Path(__file__).resolve().parents[1] / "examples" / "connection-cases.json"
LABELS = {
    "exact": "Positive / exact term",
    "wrong_term": "Positive / other term",
    "missed": "Positive / silent",
    "false_positive": "Negative / reported",
    "true_negative": "Negative / silent",
}


def first_term(rows):
    """A pair can return at most one question. Fail loudly if its format changes."""
    if not rows:
        return None
    row, = rows
    match = re.search(r"“([^”]+)”", row["question"])
    if not match:
        raise ValueError("Expected a quoted term in the connection question")
    return match[1]


def outcome(target, term):
    if target is None:
        return "true_negative" if term is None else "false_positive"
    if term is None:
        return "missed"
    return "exact" if term.casefold() == target.casefold() else "wrong_term"


def evaluate(cases, *, include_loose=False):
    modes = ("baseline", "current", "loose") if include_loose else ("baseline", "current")
    totals = {mode: dict.fromkeys(LABELS, 0) for mode in modes}
    results = []
    for case in cases:
        notes = {"a.md": case["left"], "b.md": case["right"]}
        row = {
            "id": case["id"],
            "target": case["target"],
            "baseline": first_term(wander.across(notes)),
            "current": first_term(wander.across(notes, focused=True)),
        }
        if include_loose:
            row["loose"] = first_term(wander.across(notes, focused=True, loose=True))
        for mode, counts in totals.items():
            counts[outcome(row["target"], row[mode])] += 1
        results.append(row)
    return {"cases": results, "totals": totals}


def _width(text):
    return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in (text or "-"))


def _pad(text, width):
    return (text or "-") + " " * (width - _width(text))


def display(report):
    print("Synthetic note pairs  (- means silence)")
    totals = report["totals"]
    labels = {"baseline": "Baseline (v0.7)", "current": "Default", "loose": "Loose"}
    keys = ["id", "target", *totals]
    header = ["ID", "Expected", *(labels[k] for k in totals)]
    rows = [header, *[[row[k] for k in keys] for row in report["cases"]]]
    widths = [max(map(_width, col)) + 2 for col in zip(*rows)]
    for row in rows:
        print("".join(_pad(cell, width) for cell, width in zip(row, widths)).rstrip())
    print("\n" + "Outcome".ljust(29) + "".join(labels[k].ljust(19) for k in totals).rstrip())
    for key, label in LABELS.items():
        print(label.ljust(29) + "".join(str(t[key]).ljust(19) for t in totals.values()).rstrip())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print terms and counts as JSON")
    parser.add_argument("--loose", action="store_true", help="Also report the optional loose mode")
    parser.add_argument("--set", choices=("initial", "revision", "test"), default="initial",
                        help="Use the 20 initial pairs, 16 revision pairs or 24 final test pairs")
    args = parser.parse_args()
    source = CASES.with_name({"initial": CASES.name, "revision": "connection-holdout.json",
                              "test": "connection-test.json"}[args.set])
    report = evaluate(json.loads(source.read_text(encoding="utf8")), include_loose=args.loose)
    if args.json:
        print(json.dumps(report))
    else:
        display(report)


if __name__ == "__main__":
    main()
