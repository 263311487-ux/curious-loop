"""Choose one useful action per bounded foreground pass."""

from importlib.resources import files
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace

from . import bridge, docs_probe, engine, experiment, holdout, inquiry, interests, ollama, planner, seek, wander


def _validate(args):
    if args.demo:
        if (args.notes or args.memory or args.loose or args.table or args.csv or args.manifest or args.ollama
                or args.second_table
                or args.model_budget is not None or args.checks != 1 or args.interval != 60
                or args.explore_every != 3):
            raise ValueError("--demo uses bundled inputs and its own temporary notebook and budget")
        return
    if not args.memory or not (args.notes or args.csv):
        raise ValueError("Choose --memory and at least one --notes or --csv input")
    if not args.notes and (args.manifest or args.table or args.ollama):
        raise ValueError("--table, --manifest and --ollama require a primary --notes file")
    if not 1 <= args.checks <= 60 or not 5 <= args.interval <= 3600:
        raise ValueError("Use 1–60 checks, with an interval of 5–3600 seconds")
    if not 2 <= args.explore_every <= 100:
        raise ValueError("--explore-every must be 2–100")
    if args.model_budget is not None and (not args.ollama or not 1 <= args.model_budget <= 3):
        raise ValueError("--model-budget requires --ollama and must be 1–3")
    if len(args.notes) > 12:
        raise ValueError("Choose at most 12 notes")
    if args.second_table and (len(args.notes) != 2 or not args.table or args.ollama is not None):
        raise ValueError("--second-table needs two --notes and --table. Omit --ollama for local paired rechecks")
    paths = [*args.notes, *(p for p in (args.table, args.second_table, args.manifest, args.csv) if p)]
    names = {p.name.casefold() for p in paths if p.name.strip() and p.name.isprintable()}
    if len(names) != len(paths):
        raise ValueError("Choose distinct, printable input filenames")


def _inputs(args, primary):
    docs = {path.name: engine.read(path) for path in args.notes}
    if sum(len(text.encode()) for text in docs.values()) > engine.MAX_INPUT:
        raise ValueError("Choose notes totaling at most 1 MiB")
    prepared = None
    if args.second_table:
        prepared = bridge.inputs(args.notes, [args.table, args.second_table], docs=docs)
    elif args.table or args.ollama:
        prepared = inquiry.inputs(primary, args.table, text=docs[primary.name])
    candidates = []
    if args.csv:
        candidates.extend(experiment.discover(engine.read(args.csv), args.csv.name))
    if args.manifest:
        for row in docs_probe.discover(docs[primary.name], primary.name, engine.read(args.manifest)):
            candidates.append({**row, "manifest": args.manifest.name})
    withheld = 0
    if len(docs) > 1:
        connections, withheld = wander.screen(docs, loose=args.loose)
        candidates.extend(connections)
    for name, text in docs.items():
        candidates.extend(wander.discover(text, name, limit=32))
        candidates.extend(engine.leads(text, name))
    return prepared, candidates, withheld


def _model(args, primary, prepared, book, leads, reviews, remaining):
    """One proposal per idle pass. Persist abstentions without saving prompts."""
    lines, data, schema = prepared
    scope = inquiry.digest([primary.name, args.table.name if args.table else None])
    feedback = {r["parent"]: r.get("outcome", "unclear") for r in reviews}
    scoped = [r for r in leads if r["kind"] == "inquiry" and r.get("scope") == scope
              and isinstance(r.get("thread"), str)]
    prior = {r["thread"]: r for r in scoped}
    recent = [inquiry._hint(r, feedback) for r in scoped[-6:]]
    profile = interests.profile(leads, reviews)
    prompt = inquiry.ask(lines, schema, recent, profile)
    # Time decay alone must never trigger another generation. Include the
    # underlying votes, not a continuously changing floating-point score.
    allowed = inquiry.visible_topics(lines, schema)
    votes = [(item["topic"], item["useful"], item["dismissed"])
             for item in profile if item["topic"] in allowed]
    key = inquiry.digest([args.ollama, scope, lines, schema, recent, sorted(votes)])
    stop = book.root / f"{key}.quiet"
    if stop.exists():
        return None, "This model already stopped on the same context.", 0
    if not remaining:
        return None, "The model budget for this run is spent.", 0
    raw = ollama.propose(prompt, args.ollama)
    item = inquiry.parse(raw, lines, schema is not None)
    if item and data is not None:
        # Validate the entire test before indexing fields to identify a repeat.
        holdout.check(data, item["test"])
    # Local rechecks own existing comparisons, including when a quote disappeared.
    if item and inquiry._key(item, scope) not in prior:
        parent = None
        if scoped and feedback.get(scoped[-1]["id"]) != "dismissed":
            parent = scoped[-1]["id"]
        source = SimpleNamespace(notes=primary, table=args.table)
        row = inquiry._receipt(item, source, scope, data, "Ollama · " + args.ollama, prior, parent)
        saved = engine.select([row], 1, book)
        if saved:
            return saved[0], "No local lead remained. The model proposed a new question.", 1
    try:
        with stop.open("x", encoding="utf8"):
            pass
    except FileExistsError:
        pass
    return None, "The model declined or repeated a previous question.", 1


def _reason(row, due, leads):
    if row["kind"] == "seek":
        if row["prior_remaining"] != row["remaining"]:
            return "The new sample changed which hypotheses still fit the checks."
        return "A checked mean or sample size changed for the saved hypotheses."
    if row["kind"] in ("inquiry", "bridge"):
        if row["status"] != row["prior_status"]:
            return "New data changed the verdict on a saved prediction."
        return "The means or sample sizes changed on a saved prediction."
    if "prior_evidence" in row and row["status"] != "open":
        return "A previous comparison changed."
    if row.get("parent"):
        return ("A saved reversal allows one more mix check." if row["kind"] == "mix-check"
                else "A review requested this follow-up.")
    if row["status"] != "open":
        return "A new counterexample takes priority over open questions."
    topics = interests.topics(row)
    if due and topics and set(topics).isdisjoint(t for r in leads for t in interests.topics(r)):
        return "This exploration turn favors a new topic."
    if row["kind"] == "connection":
        return "Two passages share a term. The analogy still needs testing."
    return "An unfinished question ranked first among the remaining leads."


def _pass(args, remaining):
    primary = args.notes[0] if args.notes else None
    prepared, candidates, withheld = _inputs(args, primary)
    book = engine.Notebook(args.memory)
    leads, reviews = book.load()
    changed = []
    if args.second_table:
        changed = bridge.revisit(prepared, leads, reviews)
    elif args.table:
        changed = inquiry.revisit(primary, args.table, leads, reviews, prepared=prepared)
        changed.extend(seek.revisit(primary, args.table, leads, reviews, prepared))
        changed.sort(key=lambda r: (r["prior_remaining"] == r["remaining"] if r["kind"] == "seek"
                                    else r["status"] == r["prior_status"]))
    due = planner.next_open_index(leads) % args.explore_every == 0
    options = SimpleNamespace(notes=primary, csv=args.csv, manifest=args.manifest, wander=False)
    ranked = planner.plan(options, candidates, leads, reviews, exploration_due=due)
    known = {row["id"] for row in leads}
    fresh = (r for r in [*changed, *ranked] if engine.identify(r) not in known)
    rows = engine.select(fresh, 1, book)
    if rows:
        return rows[0], _reason(rows[0], due, leads), 0, withheld
    if args.ollama:
        return (*_model(args, primary, prepared, book, leads, reviews, remaining), withheld)
    return None, "No new lead or changed comparison to report.", 0, withheld


def _run(args):
    remaining = args.model_budget or int(bool(args.ollama))
    for number in range(1, args.checks + 1):
        if number > 1 and not args.demo:
            time.sleep(args.interval)
        row, reason, used, withheld = _pass(args, remaining)
        remaining -= used
        if row or args.explain or args.demo:
            event = {"pass": number, "action": "report" if row else "quiet", "receipt": row}
            if args.explain or args.demo:
                if withheld:
                    pairs = "pair" if withheld == 1 else "pairs"
                    reason += f" Filtered weak matches in {withheld} note {pairs}. Use --loose to include them."
                event.update(reason=reason, model_calls=used, model_budget_left=remaining,
                             weak_pairs_held=withheld)
            yield event


def pulse(args):
    _validate(args)
    if not args.demo:
        yield from _run(args)
        return
    # The accelerated replay uses exactly the same planner, history and checks.
    bundle = json.loads(files("curious").joinpath("data").joinpath("pulse.json").read_text(encoding="utf8"))
    with TemporaryDirectory() as folder:
        root = Path(folder)
        (root / "revised").mkdir()
        for name, text in bundle.items():
            with (root / name).open("x", encoding="utf8", newline="") as out:
                out.write(text)
        notes = [root / name for name in ("pilot.md", "studio.md", "greenhouse.md")]
        proposals = [root / name for name in ("pilot.proposal.json", "pilot.followup.json")]
        memory = root / "book"
        inquiry.investigate(SimpleNamespace(
            notes=notes[0], table=root / "pilot.csv", memory=memory, proposal=proposals,
            ollama=None, rounds=1, prompt=False, json=False))
        replay = SimpleNamespace(**vars(args))
        replay.notes, replay.table = notes, root / "revised" / "pilot.csv"
        replay.memory, replay.checks = memory, 3
        yield from _run(replay)
