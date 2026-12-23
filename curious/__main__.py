"""Command-line interface. All paths must be supplied explicitly."""

import argparse
import json
from pathlib import Path
import sys
import time

from . import __version__, engine, interests, planner


def parser():
    cli = argparse.ArgumentParser(prog="curious-loop", description="Give your AI a mind that wonders.")
    cli.add_argument("--version", action="version", version=__version__)
    sub = cli.add_subparsers(required=True, dest="command")
    discover = sub.add_parser("discover", help="Choose a hidden result that teaches us about other cases")
    discover.add_argument("--demo", action="store_true", help="Watch a simulated host reveal two results")
    drive = sub.add_parser("drive", help="Select a useful binary check from a JSON request on stdin")
    demos = drive.add_mutually_exclusive_group()
    demos.add_argument("--demo", action="store_true", help="Replay the three-room example offline")
    demos.add_argument("--learn-demo", action="store_true", help="Show how feedback changes the next choice")
    notice = sub.add_parser("notice", help="Find one question in categorical records on stdin")
    notice.add_argument("--demo", action="store_true", help="Compare simulated carriers and packaging offline")
    goals = sub.add_parser("goals", help="Choose and test a next-event prediction without a target")
    source = goals.add_mutually_exclusive_group()
    source.add_argument("--demo", nargs="?", const="auto",
                        choices=("auto", "stable", "switch", "noise", "shift", "familiar"),
                        help="Replay simulated jobs. With --progress use shift, familiar, stable or noise.")
    source.add_argument("--stream", action="store_true", help="Read one event per line and flush each update")
    goals.add_argument("--progress", action="store_true", help="Choose predictions that are improving on fresh events")
    goals.add_argument("--cost", type=float, help="Minimum Brier improvement with --progress (0.01–1, default 0.05)")
    resume = sub.add_parser("resume", help="Carry a prediction across chats and revisit it when a pattern reverses")
    mode = resume.add_mutually_exclusive_group()
    mode.add_argument("--demo", nargs="?", const="reverse", choices=("reverse", "stable", "dismiss"),
                      help="Replay simulated jobs over multiple chats")
    mode.add_argument("--memory", type=Path, help="Append one turn in a private directory outside the project")
    resume.add_argument("--show", action="store_true", help="Inspect --memory for this project without writing")
    trail = sub.add_parser("trail", help="Resume an open comparison when verified evidence arrives")
    mode = trail.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true", help="Replay four outcomes and one dismissal offline")
    mode.add_argument("--calibration-demo", action="store_true", help="Vary agreement across 32 historical pairs")
    mode.add_argument("--memory", type=Path, help="Append one turn to an existing private directory outside the project")
    trail.add_argument("--show", action="store_true", help="Inspect --memory for this working directory without writing")
    gap = sub.add_parser("gap", help="Propose a missing comparison from verified records on stdin")
    gap.add_argument("--demo", action="store_true", help="Generate a test and compare both simulated results")
    watch = sub.add_parser("watch", help="Learn expectations and ask when verified events contradict them")
    source = watch.add_mutually_exclusive_group()
    source.add_argument("--demo", nargs="?", const="shift", choices=("stable", "burst", "shift"),
                        help="Replay simulated builds offline")
    source.add_argument("--stream", action="store_true", help="Read one event per line and flush each update")
    sub.add_parser("mcp", help="Serve curiosity tools over stdio with the optional MCP SDK")
    enable = sub.add_parser("enable", help="Add curiosity to a project's normal AI conversations",
                            description="Create project instructions or append a reviewed block with a backup.")
    enable.add_argument("project", type=Path, help="Existing project directory")
    enable.add_argument("--host", choices=("codex", "claude", "gemini"), default="codex",
                        help="Choose AGENTS.md (default), CLAUDE.md or GEMINI.md.")
    enable.add_argument("--preview", action="store_true", help="Show what would be added without writing")
    enable.add_argument("--discover", action="store_true", help="Choose an informative missing result")
    enable.add_argument("--drive", action="store_true", help="Add the optional evidence selection routine")
    enable.add_argument("--notice", action="store_true", help="Add the optional question discovery routine")
    enable.add_argument("--watch", action="store_true", help="Ask when an established event pattern breaks")
    enable.add_argument("--goals", action="store_true", help="Find a new goal in ordered events")
    enable.add_argument("--progress", action="store_true", help="Include --goals and rank by learning progress")
    enable.add_argument("--resume", action="store_true", help="Resume predictions from host-supplied history")
    enable.add_argument("--gap", action="store_true", help="Propose an untried combination that separates two rules")
    enable.add_argument("--trail", action="store_true", help="Follow a comparison across verified turns")
    enable.add_argument("--calibrate", action="store_true",
                        help="Include --trail and use an optional earlier cohort of paired observations")
    enable.add_argument("--remember", action="store_true",
                        help="Opt into one open question across chats. Local history retains closed entries.")
    enable.add_argument("--backup-dir", type=Path,
                        help="Existing private directory outside the project, required to append")
    thought = sub.add_parser("thought", help="Use the opt-in notebook from the enabled project root")
    actions = thought.add_subparsers(required=True, dest="action")
    actions.add_parser("show", help="Show the open question as JSON or null")
    actions.add_parser("keep", help="Read question, prediction and falsifier as JSON from standard input")
    actions.add_parser("path", help="Print the local notebook location without opening it")
    actions.add_parser("close", help="Close a settled or dismissed question").add_argument("id")
    explore = sub.add_parser("explore", help="Pick and check one lead in a local folder",
                             description="Check visible top-level Markdown, CSV and package.json files. "
                                         "No model or project commands. Only --trace uses Git.")
    explore.add_argument("folder", nargs="?", type=Path, help="One directory to examine, without recursion")
    explore.add_argument("--list", action="store_true", help="Preview eligible filenames without reading contents")
    explore.add_argument("--memory", type=Path, help="Private notebook to remember findings between passes")
    explore.add_argument("--trace", action="store_true", help="Also check up to 20 first parents at HEAD for a new missing script")
    explore.add_argument("--checks", type=int, default=1, help="Foreground passes, 1–60. Multiple passes need --memory")
    explore.add_argument("--interval", type=int, default=60, help="Seconds between passes, 5–3600")
    explore.add_argument("--demo", action="store_true", help="Run four passes on bundled public examples")
    explore.add_argument("--json", action="store_true", help="One JSON object per pass")
    explore.add_argument("--explain", action="store_true", help="Include scope, decisions and quiet passes")
    trace = sub.add_parser("trace", help="Find when a README and npm scripts began to disagree",
                           description="Compare committed root README.md and package.json files locally "
                                       "with Git 2.45+ or use the offline demo without Git.")
    trace.add_argument("repo", nargs="?", type=Path, help="Local Git repository root or bare directory")
    trace.add_argument("--demo", action="store_true", help="Replay two pinned clean-css records offline")
    trace.add_argument("--rev", help="Start at HEAD (default) or a full commit ID")
    trace.add_argument("--depth", type=int, help="Maximum first-parent comparisons, 1–200 (default 50)")
    trace.add_argument("--script", metavar="NAME", help="Look for this exact name instead of the first mismatch")
    trace.add_argument("--json", action="store_true", help="Print one JSON report with full commit IDs")
    lab = sub.add_parser("lab", help="Save the offline experiment lab as a single HTML file")
    lab.add_argument("--html", type=Path, required=True, help="New .html file to create")
    pairs = sub.add_parser("paired", help="Find gains and losses hidden by a benchmark score")
    inputs = pairs.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--demo", action="store_true", help="Compare two published SWE-bench Verified runs")
    inputs.add_argument("--csv", type=Path, help="One task,group,before,after row per matched task")
    inputs.add_argument("--html", type=Path, help="Create an offline comparison page")
    seek = sub.add_parser("seek", help="Choose what to check next among competing hypotheses")
    seek.add_argument("--notes", type=Path, help="Short Markdown note")
    seek.add_argument("--table", type=Path, help="Held-out numeric CSV")
    seek.add_argument("--memory", type=Path, help="Private notebook for reviews and rechecks")
    seek.add_argument("--budget", type=int, help="Automatic comparisons, 1–3 (default 3)")
    seek.add_argument("--prefer", metavar="METRIC", help="Break ties in favor of one metric")
    seek.add_argument("--audit", action="store_true", help="Separately check every unused metric after stopping")
    samples = seek.add_mutually_exclusive_group()
    samples.add_argument("--alternate", action="store_true", help="Use the second demo sample")
    samples.add_argument("--unexpected", action="store_true", help="Use the third demo sample")
    modes = seek.add_mutually_exclusive_group(required=True)
    modes.add_argument("--demo", action="store_true", help="Use saved hypotheses and synthetic tickets")
    modes.add_argument("--html", type=Path, help="Export the interactive demo to a new file")
    modes.add_argument("--prompt", action="store_true", help="Print what the agent would see")
    modes.add_argument("--proposal", type=Path, help="Check a saved set of hypotheses")
    modes.add_argument("--ollama", metavar="MODEL", help="Ask a trusted local model for alternatives")
    modes.add_argument("--recheck", action="store_true", help="Revisit a saved set without calling a model")
    bridge = sub.add_parser("bridge", help="Test an analogy against two separate samples")
    bridge.add_argument("--notes", type=Path, action="append", default=[], help="Repeat for notes A and B")
    bridge.add_argument("--table", type=Path, action="append", default=[], help="Repeat for CSVs A and B, in note order")
    bridge.add_argument("--memory", type=Path, help="Optional private project notebook")
    bridge.add_argument("--alternate", action="store_true", help="With --demo, replace only the second sample")
    modes = bridge.add_mutually_exclusive_group(required=True)
    modes.add_argument("--demo", action="store_true", help="Replay a saved proposal on synthetic data")
    modes.add_argument("--html", type=Path, help="Create a standalone interactive page")
    modes.add_argument("--prompt", action="store_true", help="Print what the model would see")
    modes.add_argument("--proposal", type=Path, help="Check a saved JSON reply locally")
    modes.add_argument("--ollama", metavar="MODEL", help="Ask a trusted local model about both notes")
    modes.add_argument("--recheck", action="store_true", help="Repeat a saved pair of tests without a model")
    connect = sub.add_parser("connect", help="Compare two Markdown notes without writing a notebook")
    connect.add_argument("notes", nargs="*", type=Path, help="Two notes with different filenames")
    connect.add_argument("--loose", action="store_true", help="Allow a question based on shared wording alone")
    connect.add_argument("--json", action="store_true", help="Show the match, the reason and any open question")
    connect.add_argument("--html", type=Path, help="Create a standalone page instead of reading notes")
    demo = sub.add_parser("demo", help="Try a bundled case offline")
    demo.add_argument("--case", choices=("synthetic", "stones"), default="synthetic",
                      help="Synthetic benchmark (default) or historical kidney stone counts")
    demo.add_argument("--loop", action="store_true", help="Run a two-step experiment and show when it stops")
    profile = sub.add_parser("interests", help="Inspect topics learned from explicit reviews")
    profile.add_argument("--memory", type=Path, required=True)
    profile.add_argument("--json", action="store_true", help="Return the current topic scores")
    inquiry = sub.add_parser("investigate", help="Ask a model for a grounded question and check it")
    inquiry.add_argument("--notes", type=Path, required=True, help="Short Markdown input")
    inquiry.add_argument("--table", type=Path, help="Withheld numeric CSV, with a group column")
    inquiry.add_argument("--memory", type=Path, help="Optional project-specific notebook")
    inquiry.add_argument("--rounds", type=int, default=1, help="Ollama generation limit, 1–3")
    modes = inquiry.add_mutually_exclusive_group(required=True)
    modes.add_argument("--prompt", action="store_true", help="Show only the model-facing prompt")
    modes.add_argument("--proposal", type=Path, action="append", help="Replay one JSON reply, repeat up to three times")
    modes.add_argument("--ollama", metavar="MODEL", help="Use a trusted local model at 127.0.0.1:11434")
    pulse = sub.add_parser("pulse", help="Recheck evidence or pick one new question, then stay quiet")
    pulse.add_argument("--demo", action="store_true", help="Run three accelerated passes on synthetic inputs")
    pulse.add_argument("--notes", action="append", type=Path, default=[],
                       help="Repeat up to 12 times. First file pairs with a table, manifest or model")
    pulse.add_argument("--loose", action="store_true", help="Allow weaker matches between notes")
    pulse.add_argument("--memory", type=Path, help="Private project notebook (required outside --demo)")
    pulse.add_argument("--table", type=Path, help="Numeric CSV to revisit saved predictions")
    pulse.add_argument("--second-table", type=Path, help="Recheck saved pairs with two notes and both tables")
    pulse.add_argument("--csv", type=Path, help="Grouped success counts for a reversal check")
    pulse.add_argument("--manifest", type=Path, help="package.json for the first notes file")
    pulse.add_argument("--checks", type=int, default=1, help="Foreground passes, 1–60 (default 1)")
    pulse.add_argument("--interval", type=int, default=60, help="Seconds between passes, 5–3600")
    pulse.add_argument("--explore-every", type=int, default=3, help="Favor unseen topics every N open questions (2–100)")
    pulse.add_argument("--ollama", metavar="MODEL", help="Ask a trusted local model after local leads run out")
    pulse.add_argument("--model-budget", type=int, help="Generation cap per invocation, 1–3 (default 1 with --ollama)")
    pulse.add_argument("--explain", action="store_true", help="Include decisions and quiet passes")
    pulse.add_argument("--json", action="store_true", help="One JSON object per reported pass")
    run = sub.add_parser("run", help="Investigate named files or follow a saved question")
    run.add_argument("--notes", type=Path, help="Markdown notes or README")
    run.add_argument("--manifest", type=Path, help="Corresponding package.json")
    run.add_argument("--csv", type=Path, help="CSV with variant,group,successes,trials")
    run.add_argument("--wander", action="store_true", help="Connect distant sections of the notes")
    run.add_argument("--limit", type=int, default=1, help="Maximum receipts per run (1–20)")
    run.add_argument("--memory", type=Path, help="Local folder to remember previous receipts")
    run.add_argument("--checks", type=int, default=1, help="Bounded passes, 1–60. Multiple passes require --memory")
    run.add_argument("--interval", type=int, default=60, help="Seconds between passes, 5–3600")
    run.add_argument("--surprise", action="store_true", help="Prefer topics never seen in this notebook")
    run.add_argument("--explore-every", type=int, metavar="N",
                     help="Prefer an unseen topic every Nth open question (2–100, needs --memory and --limit 1)")
    run.add_argument("--explain", action="store_true", help="Explain topic ranking for each new question")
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
    for cmd in (demo, run, record, inquiry, bridge, seek, pairs):
        cmd.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    return cli


def run(args):
    if not 1 <= args.limit <= 20:
        raise ValueError("--limit must be 1–20")
    if args.explore_every is not None:
        if not 2 <= args.explore_every <= 100:
            raise ValueError("--explore-every must be 2–100")
        if not args.memory or args.limit != 1:
            raise ValueError("--explore-every requires --memory and --limit 1")
        if args.surprise:
            raise ValueError("Choose either --explore-every or --surprise")
    if not any((args.notes, args.csv, args.memory, args.manifest)):
        raise ValueError("Choose --notes, --csv or a --memory folder with follow-ups")
    if args.wander and not args.notes:
        raise ValueError("--wander needs --notes")
    items = engine.explore(args.notes, args.manifest, args.csv)
    notebook = engine.Notebook(args.memory) if args.memory else None
    leads, reviews = notebook.load() if notebook else ([], [])
    due = False
    if args.explore_every:
        index = planner.next_open_index(leads)
        due = index % args.explore_every == 0
    ranked = planner.plan(args, items, leads, reviews, exploration_due=due)
    rows = engine.select(ranked, args.limit, notebook)
    if args.explain:
        profile = interests.profile(leads, reviews)
        votes = planner.preference(leads, reviews)
        seen = {topic for lead in leads for topic in interests.topics(lead)}
        for row in rows:
            if row["status"] == "open" and not row.get("parent"):
                tags = interests.topics(row)
                boosted = (args.surprise or due) and tags and seen.isdisjoint(tags)
                row["ranking"] = {"topics": tags,
                                  "unseen_boost": bool(boosted),
                                  "affinity": interests.affinity(row, profile),
                                  "kind_votes": votes[row["kind"]]}
                if args.explore_every:
                    row["ranking"].update(open_index=index, explore_every=args.explore_every,
                                          exploration_due=due)
    return rows


def show(items):
    for row in items:
        print(f"[{row['status'].upper()}] {row['question']}")
        print(f"  {row['source']}   /   {row['id']}")
        if row.get("parent"):
            print("  From", row["parent"])
        if "ranking" in row:
            rank = row["ranking"]
            tags = ", ".join(rank["topics"]) or "(untagged)"
            if "explore_every" in rank:
                print(f"  Open question {rank['open_index']} (explore every {rank['explore_every']}).")
                if not rank["exploration_due"]:
                    print("  Regular ranking between exploration turns.")
                elif not rank["unseen_boost"]:
                    print("  No unseen topic available this turn. Regular ranking applies.")
            if rank["unseen_boost"]:
                print("  Prioritized because this topic is new to the notebook.")
            print(f"  Topics: {tags}   /   affinity {rank['affinity']:+.4f}   /   kind votes {rank['kind_votes']:+d}")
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
    profile = interests.profile(leads, reviews)
    if args.html:
        from . import journal
        if args.html.suffix.lower() != ".html":
            raise ValueError("Choose a new .html filename")
        html = journal.render(leads, reviews, profile)
        with args.html.open("x", encoding="utf8", newline="\n") as f:
            f.write(html)
        print(f"Journal saved to {args.html}")
    elif args.json:
        print(json.dumps({"leads": leads, "reviews": reviews, "preferences": votes, "interests": profile}))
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
        if args.command == "discover":
            from . import discover
            result = discover.demo() if args.demo else discover.request(sys.stdin)
            print(json.dumps(result, indent=2))
            return 0
        if args.command == "resume":
            from . import resume
            if args.show and args.memory is None:
                raise ValueError("--show requires --memory")
            if args.memory is not None:
                from . import resume_store
                result = resume_store.run(args.memory, None if args.show else sys.stdin)
            elif args.demo:
                result = resume.demo(args.demo)
            else:
                result = resume.request(sys.stdin)
            print(json.dumps(result, indent=2))
            return 0
        if args.command == "trail":
            from . import trail
            if args.show and args.memory is None:
                raise ValueError("--show requires --memory")
            if args.memory is not None:
                from . import trail_store
                result = trail_store.run(args.memory, None if args.show else sys.stdin)
            elif args.demo:
                result = dict(simulated=True, paths=trail.demo())
            elif args.calibration_demo:
                from . import calibration
                result = dict(simulated=True, pairs=32, feedback=calibration.demo())
            else:
                result = trail.request(sys.stdin)
            print(json.dumps(result, indent=2))
            return 0
        if args.command == "gap":
            from . import gap
            result = gap.demo() if args.demo else gap.request(sys.stdin)
            print(json.dumps(result, indent=2))
            return 0
        if args.command in ("watch", "goals"):
            options = {}
            if args.command == "goals":
                from . import goals as policy
                replay = policy.goals
                options = dict(progress=args.progress, cost=args.cost)
                if args.demo == "auto":
                    args.demo = "shift" if args.progress else "switch"
            else:
                from . import watch as policy
                replay = policy.watch
            if args.stream:
                for update in policy.listen(sys.stdin, **options):
                    print(json.dumps(update), flush=True)
            else:
                if args.demo:
                    if options.get("progress"):
                        from .progress import simulated
                    else:
                        simulated = policy.simulated
                    result = dict(simulated=True, scenario=args.demo, **replay(simulated(args.demo), **options))
                    if options.get("progress"):
                        # Keep the demo readable. Normal requests return the full score table and forecasts.
                        result.pop("profile")
                        keys = ("at", "action", "question", "source", "target", "progress", "gain",
                                "review_at", "hits", "pairs", "verdict")
                        result["updates"] = [{k: u[k] for k in keys if k in u} for u in result["updates"]]
                else:
                    result = policy.request(sys.stdin, **options)
                print(json.dumps(result, indent=2))
            return 0
        if args.command == "notice":
            from . import notice
            result = notice.demo() if args.demo else notice.request(sys.stdin)
            print(json.dumps(result, ensure_ascii=True, indent=2))
            return 0
        if args.command == "drive":
            from . import drive
            if args.learn_demo:
                result = drive.learning.demo()
            else:
                result = drive.demo() if args.demo else drive.request(sys.stdin)
            print(json.dumps(result, ensure_ascii=True, indent=2))
            return 0
        if args.command == "mcp":
            from . import mcp_server
            mcp_server.serve()
            return 0
        if args.command == "enable":
            from .enable import enable
            print(enable(args.project, args.host, preview=args.preview, backup_dir=args.backup_dir,
                         remember=args.remember, drive=args.drive, notice=args.notice, watch=args.watch,
                         gap=args.gap, trail=args.trail, calibrate=args.calibrate, goals=args.goals,
                         progress=args.progress, resume=args.resume, discover=args.discover))
            return 0
        if args.command == "thought":
            from . import thought
            print(thought.run(args))
            return 0
        if args.command == "explore":
            from . import explore
            for event in explore.run(args):
                if args.json:
                    print(json.dumps(event))
                elif args.list:
                    print("\n".join(event["files"]) or "No eligible files.")
                else:
                    if args.demo or args.explain:
                        if args.demo:
                            print("DEMO · Public excerpts and a controlled edit" if event["pass"] == 1 else "")
                            if event["edited"]:
                                print("Control · Changed check to lint in the README copy.")
                        print("Pass", event["pass"], "·", event["action"].upper(), "·", event["reason"])
                        print("  Files  ", ", ".join(event["files"]) or "(none)")
                        if event["ignored"]:
                            print("  Unsupported CSV headers  ", ", ".join(event["ignored"]))
                        if event["weak_pairs_held"]:
                            print("  Weak note matches skipped  ", event["weak_pairs_held"])
                    if event["receipt"]:
                        show([event["receipt"]])
                    if "trace" in event:
                        from .trace import describe
                        report = event["trace"]
                        print("Separate check of committed HEAD")
                        print(report["reason"] if report["status"] == "unavailable" else describe(report))
                sys.stdout.flush()
            return 0
        if args.command == "trace":
            from . import trace
            if args.demo:
                if any(value is not None for value in (args.repo, args.rev, args.depth, args.script)):
                    raise ValueError("Use --demo alone or with --json")
                report = trace.demo()
            else:
                if args.repo is None:
                    raise ValueError("Supply a local repository root or use --demo")
                report = trace.investigate(args.repo, args.rev, args.depth, args.script)
            print(json.dumps(report) if args.json else trace.describe(report))
            return 0
        if args.command == "lab":
            from .lab_export import export
            export(args.html)
            print(f"Offline lab saved to {args.html}")
            return 0
        if args.command == "connect":
            if args.html:
                if args.notes or args.json or args.loose:
                    raise ValueError("Use --html alone to export the interactive page")
                from .lab_export import export
                export(args.html, "connect")
                print(f"Offline note comparison saved to {args.html}")
            else:
                from .wander import compare
                if len(args.notes) != 2 or args.notes[0].name.casefold() == args.notes[1].name.casefold():
                    raise ValueError("Supply two distinct note filenames or --html NEW_PAGE.html")
                result = compare({p.name: engine.read(p) for p in args.notes}, loose=args.loose)
                if args.json:
                    print(json.dumps(result))
                elif result["receipt"]:
                    print({"weak": "Shared wording only. Check the meanings first.",
                           "marked": "At least one note marks this phrase.",
                           "change": "Both passages mention a change or quantity."}[result["reason"]])
                    show(engine.select([result["receipt"]], 1))
                elif result["term"]:
                    print(f"QUIET · The shared wording “{result['term']}” alone is a weak clue.")
                else:
                    print("QUIET · No shared phrase to compare.")
            return 0
        if args.command == "pulse":
            from .pulse import pulse
            for event in pulse(args):
                if args.json:
                    print(json.dumps(event))
                else:
                    if "reason" in event:
                        print(f"Pass {event['pass']} · {event['action'].upper()} · {event['reason']}")
                    if event["receipt"]:
                        show([event["receipt"]])
                sys.stdout.flush()
            return 0
        if args.command == "interests":
            if not args.memory.is_dir():
                raise ValueError("Choose an existing memory directory")
            profile = interests.profile(*engine.Notebook(args.memory).load())
            if args.json:
                print(json.dumps(profile))
            elif profile:
                for item in profile:
                    print(f"#{item['topic']}  {item['score']:+.4f}  "
                          f"({item['useful']} useful, {item['dismissed']} dismissed)  {item['updated']}")
            else:
                print("No reviewed topics yet. Mark a tagged question useful or dismissed.")
            return 0
        if args.command == "history":
            return history(args)
        if args.command == "paired":
            if args.html:
                if args.json:
                    raise ValueError("Use --html alone to create an offline comparison")
                from .lab_export import export
                export(args.html, "paired")
                print(f"Offline comparison saved to {args.html}")
                return 0
            from . import paired
            if args.demo:
                from importlib.resources import files
                text = files("curious").joinpath("data").joinpath("swebench.csv").read_text(encoding="utf-8")
                source = "SWE-bench Verified · GPT 5.2 (2025-12-11) vs (high) · mini-SWE-agent 1.17.2"
            else:
                text, source = engine.read(args.csv), args.csv.name
                if text.startswith("\ufeff"):
                    raise ValueError("Use at most one UTF-8 byte order mark")
            rows = engine.select([paired.finding(paired.analyze(text), source)], 1)
        elif args.command in ("bridge", "seek"):
            if args.html:
                extra = args.command == "seek" and (args.unexpected or args.budget is not None
                                                    or args.audit or args.prefer is not None)
                if args.notes or args.table or args.memory or args.alternate or args.json or extra:
                    raise ValueError("Use --html alone to export the interactive page")
                from .lab_export import export
                export(args.html, args.command)
                print(f"Offline {args.command} demo saved to {args.html}")
                return 0
            from . import bridge, seek
            rows = (seek if args.command == "seek" else bridge).run(args)
            if args.prompt:
                print(rows)
                return 0
        elif args.command == "investigate":
            from .inquiry import investigate
            rows = investigate(args)
            if args.prompt:
                print(rows)
                return 0
        elif args.command == "demo":
            from .demo import replay
            rows = replay(args.case, args.loop)
            if args.loop and not args.json:
                show(rows)
                if args.case == "stones":
                    print("STOP · Reweighting these counts cannot establish a causal effect.")
                else:
                    print("STOP · No further mix test. New matched observations are needed.")
                return 0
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
