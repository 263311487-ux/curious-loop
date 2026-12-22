"""Plan the next local check based on the last observed evidence."""

from collections import Counter
import re

from . import engine, followup, interests, wander


def topic(row):
    """A source and one comparison define a thread. A reversal can have many rivals."""
    if row["kind"] == "reversal":
        if not isinstance(row.get("counts"), dict):
            return None
        return ("csv", row["source"], tuple(sorted(row["counts"])))
    if row["kind"] == "missing-script":
        return ("docs", re.sub(r":\d+$", "", row["source"]), row.get("manifest"), row["question"])
    if row["kind"] == "recheck" and isinstance(row.get("comparison"), list):
        parts = row["comparison"]
        if all(isinstance(part, str) for part in parts) and len(parts) >= 3:
            if parts[0] == "csv":
                return ("csv", parts[1], tuple(parts[2:]))
            if parts[0] == "docs":
                return tuple(parts)
    return None


def recheck(last, key):
    docs = key[0] == "docs"
    if docs:
        evidence = ("The current pair no longer shows this missing script. The example may have "
                    "changed, moved outside supported syntax or been removed.")
        comparison = list(key)
    else:
        evidence = ("The latest table no longer yields this strict reversal for "
                    + " and ".join(key[2]) + ". A missing group, a tie or a different winner can do that.")
        comparison = [key[0], key[1], *key[2]]
    return {
        "kind": "recheck", "source": key[1], "status": "revised", "parent": last["id"],
        "comparison": comparison, "question": "Does the previous counterexample still hold?",
        "observation": last["question"], "prior_evidence": last["evidence"],
        "prediction": "The same comparison still produces a counterexample.",
        "evidence": evidence,
        "steps": [{"label": "Repeat the check", "detail": evidence}],
        "next": "Inspect what changed before treating the underlying question as settled.",
    }


def preference(leads, reviews):
    """A small tie-breaker within exploratory leads. Measurements always take priority."""
    by_id = {lead["id"]: lead["kind"] for lead in leads}
    votes = Counter()
    for review in reviews:
        if review["parent"] in by_id:
            votes[by_id[review["parent"]]] += {"useful": 1, "dismissed": -1}.get(
                review.get("outcome"), 0)
    return votes


def next_open_index(leads):
    """Count saved top-level discoveries, so empty passes and follow-ups cost no turns."""
    return 1 + sum(row["kind"] in ("question", "connection") and row["status"] == "open"
                   and "parent" not in row for row in leads)


def plan(args, candidates, leads, reviews, *, exploration_due=False):
    # An explicit-file pass cannot establish which folder produced an explore receipt.
    leads = [row for row in leads if "folder" not in row]
    latest = {}
    for row in leads:
        key = topic(row)
        if key:
            latest[key] = row

    current = {topic(row): row for row in candidates if topic(row)}
    inspected = set()
    if args.csv:
        inspected.add(("csv", args.csv.name))
    if args.notes and args.manifest:
        inspected.add(("docs", args.notes.name, args.manifest.name))
    changes, first, pending = [], [], []
    stale = set()
    for key, last in latest.items():
        if key[:-1] not in inspected or last["kind"] == "recheck":
            continue
        if key not in current:
            changes.append(recheck(last, key))
            stale.add(last["id"])

    dismissed = {r["parent"] for r in reviews if r.get("outcome") == "dismissed"}
    for key, row in current.items():
        prior = latest.get(key)
        if prior is None:
            first.append(row)
            continue
        # Never trust a saved experiment when its source has changed. Include
        # the previous ID so A → clear → A is a new event, not a duplicate.
        previous = {k: v for k, v in prior.items()
                    if k not in ("parent", "saved_at", "id", "prior_evidence")}
        if prior["kind"] == "recheck" or engine.identify(previous) != engine.identify(row):
            changes.append({**row, "parent": prior["id"], "prior_evidence": prior["evidence"]})
            stale.add(prior["id"])
        elif prior["kind"] == "reversal" and prior["id"] not in dismissed:
            # Recompute from the current input, and attach it to the matching receipt.
            pending.append(followup.investigate({**row, "id": prior["id"]}))

    # Do not surface a manual follow-up from an older snapshot of the same test.
    latest_test = {lead["thread"]: lead["id"] for lead in leads
                   if lead["kind"] in ("inquiry", "bridge", "seek") and isinstance(lead.get("thread"), str)}
    for lead in leads:
        if (lead["kind"] in ("inquiry", "bridge", "seek") and isinstance(lead.get("thread"), str)
                and latest_test[lead["thread"]] != lead["id"]):
            stale.add(lead["id"])
    known = {r["id"] for r in leads}
    obsolete = {r["id"] for r in leads if topic(r) and latest[topic(r)]["id"] != r["id"]}
    stale.update(obsolete)
    for r in leads:
        if r.get("parent") in stale and not topic(r) and r["kind"] not in ("inquiry", "bridge", "seek"):
            stale.add(r["id"])
    active = known - stale - dismissed
    human = engine.Notebook.children(r for r in reviews if r["parent"] in active)
    questions = []
    if args.wander:
        # One term per pair of sections. Move past earlier analogies on later passes.
        questions.extend(wander.discover(engine.read(args.notes), args.notes.name, limit=32))
    questions.extend(item for item in candidates if item["status"] == "open")
    votes = preference(leads, reviews)
    profile = interests.profile(leads, reviews)
    questions.sort(key=lambda item: (-interests.affinity(item, profile), -votes[item["kind"]]))
    if exploration_due or getattr(args, "surprise", False):
        # Within open questions, give first place to wholly unseen topics.
        seen = {name for lead in leads for name in interests.topics(lead)}
        def is_familiar(item):
            names = interests.topics(item)
            return not names or not seen.isdisjoint(names)
        questions.sort(key=is_familiar)
    return [*changes, *human, *pending, *first, *questions]
