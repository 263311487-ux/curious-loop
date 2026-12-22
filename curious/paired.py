"""Ask which successes a second run kept on the same set of tasks."""

from collections import Counter, defaultdict
import csv
from io import StringIO


def _counts(pairs):
    both, neither = pairs[1, 1], pairs[0, 0]
    gained, lost = pairs[0, 1], pairs[1, 0]
    return {
        "total": both + neither + gained + lost,
        "before": both + lost, "after": both + gained,
        "both": both, "neither": neither, "gained": gained, "lost": lost,
        "net": gained - lost,
    }


def analyze(text: str) -> dict:
    """Count four paired outcomes, preserving input order for tasks that flipped."""
    if not isinstance(text, str) or len(text) > 1_048_576 or len(text.encode()) > 1_048_576:
        raise ValueError("Expected UTF-8 CSV text up to 1 MiB.")
    rows = csv.reader(StringIO(text.removeprefix("\ufeff"), newline=""), strict=True)
    tasks, groups, totals, changes = set(), defaultdict(Counter), Counter(), []
    try:
        if next((row for row in rows if row), []) != ["task", "group", "before", "after"]:
            raise ValueError("Expected CSV columns task,group,before,after in that order.")
        for row in rows:
            if not row:
                continue
            if len(row) != 4:
                raise ValueError(f"Expected four fields on line {rows.line_num}.")
            task, group, before, after = row
            task, group = task.strip(" "), group.strip(" ")
            if any(not (1 <= len(s) <= 120 and s.isprintable()) for s in (task, group)):
                raise ValueError(f"Use 1–120 printable characters for task and group on line {rows.line_num}.")
            if task in tasks:
                raise ValueError(f"Duplicate task on line {rows.line_num}. Use one row per task.")
            if before not in ("0", "1") or after not in ("0", "1"):
                raise ValueError(f"Use 0 or 1 for before and after on line {rows.line_num}.")
            tasks.add(task)
            before, after = int(before), int(after)
            groups[group][before, after] += 1
            totals[before, after] += 1
            if len(tasks) > 10_000 or len(groups) > 100:
                raise ValueError("At most 10,000 tasks and 100 groups are supported.")
            if before != after:
                changes.append({"task": task, "group": group, "before": before, "after": after})
    except csv.Error as exc:
        raise ValueError(f"Malformed CSV near line {rows.line_num}.") from exc
    if not tasks:
        raise ValueError("Expected at least one paired task.")
    return {
        **_counts(totals),
        "groups": [{"group": name, **_counts(groups[name])} for name in sorted(groups)],
        "changes": changes,
    }


def _first_change(report, group, before):
    return next(row["task"] for row in report["changes"]
                if row["group"] == group and row["before"] == before)


def finding(report: dict, source: str) -> dict:
    """Check whether every previous success remained a success, regardless of net gain."""
    if not isinstance(source, str) or not source.strip() or not source.isprintable():
        raise ValueError("Choose a printable source label.")
    before, after, total = report["before"], report["after"], report["total"]
    lost, gained = report["lost"], report["gained"]
    status = "counterexample" if lost else "measured" if before else "inconclusive"
    evidence = f"Gained {gained}, lost {lost}. Net change {report['net']:+d}."
    groups = report["groups"]
    steps = [
        {"label": "Match tasks", "detail": f"Both solved {report['both']}. Neither solved {report['neither']}."},
        {"label": "Compare groups", "detail": (
            f"{sum(g['lost'] > 0 for g in groups)} of {len(groups)} groups lost at least one task. "
            f"{sum(g['gained'] > 0 for g in groups)} gained at least one."
        )},
    ]
    # For tied scores, the number of flips is twice the loss count. The groups
    # are sorted by name, so max takes the alphabetically first tie.
    balanced = max((g for g in groups if g["net"] == 0 and g["lost"]),
                   key=lambda g: g["lost"], default=None)
    if balanced:
        name, n = balanced["group"], balanced["total"]
        dropped = _first_change(report, name, 1)
        added = _first_change(report, name, 0)
        steps.append({"label": "Look behind an unchanged score", "detail": (
            f"{name} solved {balanced['before']}/{n} before and {balanced['after']}/{n} after. "
            f"{2 * balanced['lost']} tasks changed, including {dropped} (1 → 0) and {added} (0 → 1)."
        )})
        action = (f"Recheck {dropped} and {added} in {name} under matched conditions. "
                  "Do both changes repeat?")
    elif lost:
        group = max(groups, key=lambda g: g["lost"])
        example = _first_change(report, group["group"], 1)
        action = (f"Inspect {example} in {group['group']} (1 → 0). "
                  "Repeat both runs under matched conditions before attributing the change.")
    elif before:
        action = "Repeat on a fresh set of matched tasks to check whether retention holds."
    else:
        evidence += " There were no prior successes to retain."
        action = "Include tasks the first run solved to test retention."
    return {
        "kind": "paired", "source": source, "status": status,
        "question": "Did the second run keep every task the first run solved?",
        "observation": f"Solved {before}/{total} before and {after}/{total} after on the same tasks.",
        "prediction": "Every task solved before is still solved after.",
        "evidence": evidence, "next": action, "comparison": report, "steps": steps,
    }
