"""Command-line interface. All paths must be supplied explicitly."""

import argparse
import json
from pathlib import Path
import sys
import time

from . import __version__, engine, experiment, planner


def parser():
    cli = argparse.ArgumentParser(prog="curious-loop", description="Find one question worth testing.")
    cli.add_argument("--version", action="version", version=__version__)
    sub = cli.add_subparsers(required=True, dest="command")
    demo = sub.add_parser("demo", help="Try a synthetic evaluation offline")
    inquiry = sub.add_parser("investigate", help="Ask a model for a grounded question and check it")
    inquiry.add_argument("--notes", type=Path, required=True, help="Short Markdown input")
    inquiry.add_argument("--table", type=Path, help="Withheld numeric CSV, with a group column")
    inquiry.add_argument("--memory", type=Path, help="Optional project-specific notebook")
    inquiry.add_argument("--rounds", type=int, default=1, help="Ollama generation limit, 1–3")
    modes = inquiry.add_mutually_exclusive_group(required=True)
    modes.add_argument("--prompt", action="store_true", help="Show only the model-facing prompt")
    modes.add_argument("--proposal", type=Path, action="append", help="Replay one JSON reply, repeat up to three times")
    modes.add_argument("--ollama", metavar="MODEL", help="Use a trusted local model at 127.0.0.1:11434")
    run = sub.add_parser("run", help="Investigate named files or follow a saved question")
    run.add_argument("--notes", type=Path, help="Markdown notes or README")
    run.add_argument("--manifest", type=Path, help="Corresponding package.json")
    run.add_argument("--csv", type=Path, help="CSV with variant,group,successes,trials")
    run.add_argument("--wander", action="store_true", help="Connect distant sections of the notes")
    run.add_argument("--limit", type=int, default=1, help="Maximum receipts per run (1–20)")
    run.add_argument("--memory", type=Path, help="Local folder to remember previous receipts")
    run.add_argument("--checks", type=int, default=1, help="Bounded passes, 1–60. Multiple passes require --memory")
    run.add_argument("--interval", type=int, default=60, help="Seconds between passes, 5–3600")
    run.add_argument("--quiet", action="store_true", help="Stay silent on no new leads")
    record = sub.add_parser("record", help="Attach a review and optional follow-up once")
    record.add_argument("id", help="ID of a saved receipt")
    record.add_argument("--memory", type=Path, required=True)
    record.add_argument("--result", required=True)
    record.add_argument("--evidence", required=True)
    record.add_argument("--follow-up")
    record.add_argument("--outcome", choices=["useful", "dismissed", "unclear"], default="unclear")
    history = sub.add_parser("history", help="Read a notebook or create an offline journal")
    history.add_argument("--memory", type=Path, required=True)
    history.add_argument("--html", type=Path, help="New HTML file to write")
    history.add_argument("--json", action="store_true", help="Return leads, reviews and preferences")
    for cmd in (demo, run, record, inquiry):
        cmd.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    return cli


def run(args):
    if not 1 <= args.limit <= 20:
        raise ValueError("--limit must be 1–20")
    if not any((args.notes, args.csv, args.memory, args.manifest)):
        raise ValueError("Choose --notes, --csv or a --memory folder with follow-ups")
    if args.wander and not args.notes:
        raise ValueError("--wander needs --notes")
    items = engine.explore(args.notes, args.manifest, args.csv)
    notebook = engine.Notebook(args.memory) if args.memory else None
    leads, reviews = notebook.load() if notebook else ([], [])
    ranked = planner.plan(args, items, leads, reviews)
    return engine.select(ranked, args.limit, notebook)


def show(items):
    for row in items:
        print(f"[{row['status'].upper()}] {row['question']}")
        print(f"  {row['source']}   /   {row['id']}")
        if row.get("parent"):
            print("  From", row["parent"])
        for key in ("observation", "prediction", "evidence", "next"):
            print(f"  {key.capitalize():12} {row[key]}")
        if row.get("origin"):
            print("  Proposed by ", row["origin"])
            print("  Falsifier   ", row["falsifier"])
        if row.get("prior_evidence"):
            print("  Earlier check", row["prior_evidence"])
        for i, step in enumerate(row["steps"], 1):
            print(f"    {i}. {step['label']} — {step['detail']}")


def history(args):
    if not args.memory.is_dir():
        raise ValueError("Choose an existing memory directory")
    if args.json and args.html:
        raise ValueError("Choose one of --html or --json")
    leads, reviews = engine.Notebook(args.memory).load()
    votes = planner.preference(leads, reviews)
    if args.html:
        from . import journal
        if args.html.suffix.lower() != ".html":
            raise ValueError("Choose a new .html filename")
        html = journal.render(leads, reviews)
        with args.html.open("x", encoding="utf8", newline="\n") as f:
            f.write(html)
        print(f"Journal saved to {args.html}")
    elif args.json:
        print(json.dumps({"leads": leads, "reviews": reviews, "preferences": votes}))
    else:
        print(f"{len(leads)} leads, {len(reviews)} reviews")
        for row in leads:
            print(f"{row['id']} [{row['status']}] {row['question']}")
            if row.get("parent"):
                print("  From", row["parent"])
            print(" ", row["evidence"])
        for review in reviews:
            print(f"Review for {review['parent']} ({review.get('outcome', 'unclear')})")
            print(" ", review["result"], "—", review["evidence"])
    return 0


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    args = parser().parse_args()
    try:
        if args.command == "history":
            return history(args)
        if args.command == "investigate":
            from .inquiry import investigate
            rows = investigate(args)
            if args.prompt:
                print(rows)
                return 0
        elif args.command == "demo":
            csv = ("variant,group,successes,trials\nAtlas,Easy,81,90\nAtlas,Hard,2,10\n"
                   "Birch,Easy,10,10\nBirch,Hard,27,90\n")
            rows = engine.select(experiment.discover(csv, "synthetic/results.csv"), 1)
        elif args.command == "run":
            if not 1 <= args.checks <= 60 or not 5 <= args.interval <= 3600:
                raise ValueError("Use 1–60 checks, with an interval of 5–3600 seconds")
            if args.checks > 1:
                if not args.memory:
                    raise ValueError("--checks above 1 requires --memory")
                for i in range(args.checks):
                    if i:
                        time.sleep(args.interval)
                    rows = run(args)
                    if rows:
                        if args.json:
                            print(json.dumps(rows, ensure_ascii=True))
                        else:
                            show(rows)
                        sys.stdout.flush()
                return 0
            rows = run(args)
        else:
            review = engine.Notebook(args.memory).record(
                args.id, args.result, args.evidence, args.follow_up, args.outcome
            )
            print(json.dumps(review, ensure_ascii=True) if args.json else f"Review saved for {args.id}.")
            return 0
        if args.json:
            print(json.dumps(rows, ensure_ascii=True))
        elif rows:
            show(rows)
        elif not getattr(args, "quiet", False):
            print("No new leads from these inputs.")
        return 0
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError, RecursionError) as exc:
        print(f"curious-loop: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
