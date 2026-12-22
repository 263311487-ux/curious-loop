"""Exhaust the 27 synthetic sign patterns for the four support desk scenarios."""

import argparse
from importlib.resources import files
from itertools import product
import json

from curious.holdout import Table
from curious.seek import plan


# Compared with a right-hand mean of 2. Duplicate rows meet the table minimum.
VALUES = {"lt": "1", "eq": "2", "gt": "3"}
FIXED_ORDER = ("close_s", "corrections")


def sample(left, right, observed):
    header = ",".join(["group", *observed])
    a = ",".join([left, *(VALUES[sign] for sign in observed.values())])
    b = ",".join([right, *("2" for _ in observed)])
    return Table("\n".join([header, a, b, a, b]))


def matches_fixed_order(path):
    """Replay two preselected metrics with the same early stop at zero or one survivor."""
    checked = []
    remaining = None
    for metric in FIXED_ORDER:
        checked.append(metric)
        matches = path["fixed_first"][metric]
        remaining = matches if remaining is None else [i for i in remaining if i in matches]
        if len(remaining) <= 1:
            break
    return checked == path["checked"] and remaining == path["remaining"]


def summarize(paths, metrics):
    return {
        "paths": len(paths),
        "first_column_remaining": sum(len(p["first_column"]) for p in paths),
        "fixed_first_remaining": {m: sum(len(p["fixed_first"][m]) for p in paths) for m in metrics},
        "one_check_remaining": sum(len(p["one_check"]) for p in paths),
        "fixed_order_matches": sum(matches_fixed_order(p) for p in paths),
        "stopped_after": {str(i): sum(len(p["checked"]) == i for p in paths) for i in (1, 2, 3)},
        "isolated": sum(p["stop"] == "isolated" for p in paths),
        "contradiction": sum(p["stop"] == "contradiction" for p in paths),
        "isolated_but_refuted": sum(p["stop"] == "isolated" and not p["full_match"] for p in paths),
    }


def evaluate():
    case = json.loads(files("curious").joinpath("data").joinpath("seek.json").read_text(encoding="utf8"))["en"]
    proposal = case["proposal"]
    predictions = [h["prediction"] for h in proposal["hypotheses"]]
    metrics = Table(case["csv"]).schema()["columns"]
    if (len(metrics) != 3 or not set(FIXED_ORDER) <= set(metrics)
            or any(set(pred) != set(metrics) for pred in predictions)):
        raise ValueError("This exhaustive comparison expects three metrics for every scenario")
    first = metrics[0]
    paths = []
    for signs in product(VALUES, repeat=len(metrics)):
        observed = dict(zip(metrics, signs, strict=True))
        table = sample(proposal["left"], proposal["right"], observed)
        one = plan(proposal, table, budget=1, prefer="")
        run = plan(proposal, table, budget=3, prefer="")
        fixed = {m: [i for i, pred in enumerate(predictions) if pred[m] == observed[m]] for m in metrics}
        paths.append({
            "observed": observed,
            "first_column": fixed[first],
            "fixed_first": fixed,
            "one_check": one["remaining"],
            "checked": [step["metric"] for step in run["steps"]],
            "stop": run["stop"],
            "remaining": run["remaining"],
            "full_match": [i for i, pred in enumerate(predictions) if pred == observed],
        })
    return {
        "first_metric": first,
        "selected_metric": paths[0]["checked"][0],
        "fixed_order": list(FIXED_ORDER),
        "groups": {
            "all": summarize(paths, metrics),
            "covered": summarize([p for p in paths if p["full_match"]], metrics),
            "outside": summarize([p for p in paths if not p["full_match"]], metrics),
        },
        "paths": paths,
        "scope": "Each synthetic sign pattern is counted once. Real-world frequencies are unknown.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Include the individual paths and zero-based indices")
    args = parser.parse_args()
    report = evaluate()
    if args.json:
        print(json.dumps(report))
        return
    print(report["scope"])
    print("Covered means all three observed signs match one scenario. Outside means none matches.")
    total = report["groups"]["all"]
    print(f"Total candidates left after one check. Each metric is a fixed first choice."
          f" Seek selected {report['selected_metric']}.")
    metrics = total["fixed_first_remaining"]
    print(f"{'group':8} {'paths':>5}" + "".join(f"  {m:>12}" for m in metrics) + "  selected")
    for label, stats in report["groups"].items():
        totals = "".join(f"  {stats['fixed_first_remaining'][m]:12}" for m in metrics)
        print(f"{label:8} {stats['paths']:5}{totals}  {stats['one_check_remaining']:8}")
    counts = total["stopped_after"]
    print(f"Up to three checks. Stopped after 1 / 2 / 3 checks in {counts['1']} / {counts['2']} / {counts['3']} paths.")
    print(f"Checking {' then '.join(report['fixed_order'])} with early stopping gives the same checks"
          f" and survivors on {total['fixed_order_matches']}/{total['paths']} paths in this example.")
    print(f"{total['contradiction']} paths ruled out all scenarios. Of {total['isolated']} single survivors,"
          f" {total['isolated_but_refuted']} conflict with unchecked metrics.")


if __name__ == "__main__":
    main()
