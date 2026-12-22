"""Select one finding from a bounded, nonrecursive directory or a public replay."""

import csv
from importlib.resources import files
from io import StringIO
from itertools import islice
import os
import time

from . import docs_probe, engine, experiment, followup, inquiry, paired, planner, scope, trace, wander


def _tables(name, text):
    """Only an exact supported header makes a CSV evidence for a recheck."""
    try:
        header = next((row for row in csv.reader(StringIO(text, newline=""), strict=True) if row), [])
    except csv.Error:
        return None, []
    if header == ["task", "group", "before", "after"]:
        report = paired.analyze(text)
        # File order alone must not cause a new alert. Keep only counts, a
        # digest and the examples used by the receipt, even for a 10k-row table.
        report["changes"].sort(key=lambda row: row["task"])
        row = paired.finding(report, name)
        row["comparison"] = {k: v for k, v in report.items() if k not in ("changes", "groups")}
        row["outcomes"] = inquiry.digest(report)
        return "paired", [row]
    if len(header) == 4 and {k.strip() for k in header} == {"variant", "group", "successes", "trials"}:
        rows = experiment.discover(text, name)
        for row in rows:
            extra = followup.investigate({**row, "id": engine.identify(row)})
            row["steps"].append({"label": extra["question"], "detail": extra["evidence"]})
            row["next"] = extra["next"]
        return "csv", rows
    return None, []


def _topic(row):
    if row["kind"] == "paired":
        return ("paired", row["source"].casefold())
    key = planner.topic(row)
    if key:
        return (key[0], *(name.casefold() for name in key[1:-1]), key[-1])


def _same_evidence(previous, row):
    original = {k: v for k, v in previous.items() if k not in ("id", "parent", "saved_at", "prior_evidence")}
    original["source"] = row["source"]
    if "manifest" in row:
        original["manifest"] = row["manifest"]
    return engine.identify(original) == engine.identify(row)


def _candidates(inputs):
    docs = {name: text for name, text in inputs.items() if name.casefold().endswith(".md")}
    if sum(len(text.encode()) for text in docs.values()) > engine.MAX_INPUT:
        raise ValueError("Choose Markdown totaling at most 1 MiB")
    names = {key.casefold(): key for key in inputs}
    guide, package = names.get("readme.md"), names.get("package.json")
    checked, ignored, rows = set(), [], []
    if guide and package:
        checked.add(("docs", guide.casefold(), package.casefold()))
        rows.extend({**item, "manifest": package}
                    for item in docs_probe.discover(docs[guide], guide, inputs[package], include_name=True))
    for name, text in inputs.items():
        if not name.casefold().endswith(".csv"):
            continue
        kind, findings = _tables(name, text)
        if kind:
            checked.add((kind, name.casefold()))
            rows.extend(findings)
        else:
            ignored.append(name)
    withheld = 0
    if len(docs) > 1:
        connections, withheld = wander.screen(docs)
        rows.extend(connections)
    for name, text in docs.items():
        rows.extend(islice(engine.leads(text, name), 32))
    return rows, checked, ignored, withheld


def _plan(rows, checked, history, folder, reviews):
    """Prioritize changed outcomes, then new counterexamples, then open questions."""
    latest = {key: row for row in history if (key := _topic(row))}
    known = {row["id"] for row in history}
    current = {_topic(row) for row in rows}
    active = set()
    for key, last in latest.items():
        if (key[0] in ("docs", "csv") and key[:-1] in checked and key not in current
                and last["kind"] != "recheck"):
            yield {**planner.recheck(last, planner.topic(last)), "folder": folder}
        elif last["kind"] == "recheck" and key[:-1] in checked and key not in current:
            active.add(last["id"])

    for row in rows:
        row["folder"] = folder
        prior = latest.get(_topic(row))
        if not prior:
            if row["status"] == "open":
                active.add(engine.identify(row))
            continue
        if not _same_evidence(prior, row):
            yield {**row, "parent": prior["id"], "prior_evidence": prior["evidence"]}
        else:
            active.add(prior["id"])

    # Carry a review thread forward only while its root evidence still applies.
    active.intersection_update(known)
    for row in history:
        if row["status"] == "open" and row.get("parent") in active:
            active.add(row["id"])
    for review in reviews:
        if review["parent"] in active and review.get("outcome") != "dismissed":
            for child in engine.Notebook.children([review]):
                child["folder"] = folder
                if engine.identify(child) not in known:
                    yield child

    order = ("missing-script", "paired", "reversal", "connection", "question")
    for row in sorted(rows, key=lambda r: order.index(r["kind"])):
        if _topic(row) in latest or engine.identify(row) in known:
            continue
        if row["kind"] == "paired" and row["status"] != "counterexample":
            continue
        yield row


def _reason(row):
    if not row:
        return "No new finding in the supported checks. Stop here."
    if row.get("parent") and row["status"] == "open":
        return "Your review requested a follow-up on a current finding."
    if row.get("parent"):
        return "Rechecked earlier evidence. The result changed."
    return {
        "missing-script": "A documented command has no matching script in this folder.",
        "paired": "Checking individual outcomes revealed lost successes.",
        "reversal": "Group results contradict the overall ranking.",
        "connection": "Two notes share a specific clue. The connection is untested.",
        "question": "An unresolved question remains in a note.",
    }[row["kind"]]


def _event(inputs, folder, history, book=None, repo=None, reviews=()):
    rows, checked, ignored, withheld = _candidates(inputs)
    candidates = _plan(rows, checked, history, folder, reviews)
    receipt = next(iter(engine.select(candidates, 1, book)), None)
    event = {"files": list(inputs), "ignored": ignored, "weak_pairs_held": withheld,
             "action": "report" if receipt else "quiet", "reason": _reason(receipt), "receipt": receipt}
    if repo is not None and receipt and receipt["kind"] == "missing-script":
        # The working pair and the committed pair are separate observations.
        # A missing history must never erase a valid working-tree finding.
        try:
            event["trace"] = trace.investigate(repo, depth=20, script=receipt["script"])
        except (ValueError, OSError):
            event["trace"] = {"status": "unavailable", "reason": "Cannot verify the committed pair with Git 2.45+."}
    return event


def demo(change_at=3):
    """Run the folder planner on two independent public examples and one controlled edit."""
    inputs = {
        "README.md": "\n" * 956 + "~~~sh\nnpm run bench\nnpm run browserify\nnpm run check\n~~~\n",
        "package.json": '{"scripts":{"browserify":"","bench":"","lint":"","test":""}}',
        "swebench.csv": files("curious").joinpath("data").joinpath("swebench.csv").read_text(encoding="utf8"),
    }
    history = []
    for number in range(1, 5):
        if number == change_at:
            inputs["README.md"] = inputs["README.md"].replace("npm run check", "npm run lint")
        event = _event(inputs, "public-demo", history)
        if event["receipt"]:
            history.append(event["receipt"])
        yield {**event, "demo": True, "pass": number, "edited": number == change_at}


def _pass(args):
    paths = scope.scan(args.folder)
    inputs = {path.name: scope.read(path) for path in paths}
    folder = inquiry.digest(os.path.normcase(str(args.folder.resolve())))
    book = None
    history = []
    reviews = []
    if args.memory:
        if args.memory.resolve() == args.folder.resolve():
            raise ValueError("Choose a separate private notebook directory")
        book = engine.Notebook(args.memory)
        saved, reviews = book.load()
        history = [row for row in saved if row.get("folder") == folder]
    return _event(inputs, folder, history, book, args.folder if args.trace else None, reviews)


def run(args):
    if args.demo:
        if args.folder is not None or args.list or args.memory or args.trace or args.checks != 1 or args.interval != 60:
            raise ValueError("Use --demo by itself, optionally with --json or --explain")
        yield from demo()
        return
    if args.folder is None:
        raise ValueError("Choose one directory or use --demo")
    if not 1 <= args.checks <= 60 or not 5 <= args.interval <= 3600:
        raise ValueError("Use 1–60 checks with an interval of 5–3600 seconds")
    if args.list:
        if args.trace or args.checks != 1:
            raise ValueError("--list only previews file names")
        yield {"files": [path.name for path in scope.scan(args.folder)]}
        return
    if args.checks > 1 and not args.memory:
        raise ValueError("Multiple passes need a private --memory directory")
    for n in range(args.checks):
        if n:
            time.sleep(args.interval)
        yield {**_pass(args), "pass": n + 1}
