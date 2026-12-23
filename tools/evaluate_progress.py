"""Compare one choice at event 192 on paired synthetic streams. No external data."""

import argparse
from itertools import permutations
import json
from math import fsum
from random import Random
from statistics import mean

from curious.goals import BATCH, PAIRS, _Goal, _estimate, _select, goals

FIELDS = tuple(f"x{i}" for i in range(8))
SCENARIOS = ("iid", "stable", "emerging_05", "emerging_15", "relearn", "late", "reversal")
COSTS = {"progress": 0.05, "progress_15": 0.15}
ARMS = ("snapshot", "skip_known", "surprise", *COSTS)
AT = 3 * BATCH


def sample(seed, scenario):
    """All transitions carry the active rules, including those between pairs."""
    if scenario not in SCENARIOS:
        raise ValueError(scenario)
    rng = Random(seed)
    a, b, c, d = rng.sample(FIELDS, 4)
    old = (a, b, rng.choice(("same", "opposite")))
    other = (c, d, rng.choice(("same", "opposite")))
    start = {"stable": 1, "relearn": 1, "late": 2 * BATCH}.get(scenario, BATCH)
    events = []
    for i in range(4 * BATCH):
        facts = {k: rng.random() < 0.5 for k in FIELDS}
        flip = rng.random() < (0.15 if scenario == "emerging_15" else 0.05)
        if i and scenario != "iid":
            prev = events[-1]["facts"]
            facts[b] = prev[a] == (old[2] == "same")
            if i >= start:
                reverse = (scenario == "reversal" and i >= AT) or (scenario == "relearn" and i < BATCH)
                facts[d] = (prev[c] == (other[2] == "same")) ^ flip ^ reverse
        events.append(dict(id=f"e{i + 1}", facts=facts))
    if scenario == "iid":
        return events, (), None
    if scenario == "stable":
        return events, (old, other), None
    if scenario == "relearn":
        earlier = (c, d, "same" if other[2] == "opposite" else "opposite")
        return events, (old, earlier), other
    # Labels describe the choice at 192, even if the direction subsequently reverses.
    return events, (old,), other


def split(batch):
    return tuple({key: [e["facts"][key] for e in batch[offset::2]] for key in FIELDS}
                 for offset in (0, 1))


def edge(ask):
    return (ask["source"], ask["target"], ask["direction"]) if ask else None


def surprise(old, current):
    """Always pursue the worst batch-1 forecast on batch 3. Use batch 3 for the sign."""
    x1, y1 = old
    x3, y3 = current

    def error(pair):
        source, target = pair
        model, _ = _estimate(x1[source], y1[target])
        return fsum((model[x] - y) ** 2 for x, y in zip(x3[source], y3[target]))

    a, b = max(permutations(FIELDS, 2), key=error)
    hits = sum(x == y for x, y in zip(x3[a], y3[b]))
    return a, b, "same" if hits >= PAIRS // 2 else "opposite"


def choose(prefix):
    """No arm can access the test batch or ground truth when choosing an edge."""
    old, current = split(prefix[:BATCH]), split(prefix[-BATCH:])
    # Give the novelty baseline every qualifying pair from batch 1, even if it
    # would not have won the single question available in an ordinary episode.
    skip = set()
    while known := edge(_select(BATCH, *old, skip)[1]):
        skip.add(known[:2])
    choices = dict(snapshot=edge(_select(AT, *current, set())[1]),
                   skip_known=edge(_select(AT, *current, skip)[1]),
                   surprise=surprise(old, current))
    for arm, cost in COSTS.items():
        updates = goals(prefix, progress=True, cost=cost)["updates"]
        choices[arm] = edge(next((u for u in updates if u["action"] == "ask" and u["at"] == AT), None))
    return choices


def score(choice, old, current, fresh):
    """Refit each choice identically on batch 3. Apply the original review to batch 4."""
    source, target, direction = choice
    x3, y3 = current
    model, _ = _estimate(x3[source], y3[target])
    baseline, _ = _estimate(x3[target], y3[target])
    frozen = _Goal(AT, source, target, direction == "same", model, baseline)
    result = frozen.review(*fresh)
    early, _ = _estimate(old[0][source], old[1][target])
    result["early_brier"] = fsum((early[x] - y) ** 2
                                for x, y in zip(fresh[0][source], fresh[1][target])) / PAIRS
    return result


def trial(events, familiar, emerging):
    choices = choose(events[:AT])
    old, current, fresh = (split(events[i:i + BATCH]) for i in (0, 2 * BATCH, AT))
    results = {}
    for arm, choice in choices.items():
        if choice is None:
            results[arm] = None
            continue
        row = score(choice, old, current, fresh)
        row["new"] = choice == emerging
        row["familiar"] = choice in familiar
        if arm in COSTS:
            history = goals(events, progress=True, cost=COSTS[arm])["updates"]
            review, = [u for u in history if u["action"] == "review" and u["asked_at"] == AT]
            if edge(review) != choice:
                raise ValueError("Review changed the selected edge")
            row["native_supported"] = review["verdict"] == "supported"
            row["native_brier"] = review["brier"]
            row["native_own_brier"] = review["baseline_brier"]
        results[arm] = row
    supported_at = next((u["at"] for u in goals(events)["updates"] if u["action"] == "review"
                         and u["verdict"] == "supported" and edge(u) == emerging), None)
    return results, supported_at


def summarize(trials, arm):
    rows = [r[arm] for r, _ in trials if r[arm] is not None]

    def average(name):
        return round(mean(row[name] for row in rows), 6) if rows else None

    scorecard = dict(quiet=len(trials) - len(rows), familiar=sum(r["familiar"] for r in rows),
                     new=sum(r["new"] for r in rows), supported=sum(r["verdict"] == "supported" for r in rows),
                     new_supported=sum(r["new"] and r["verdict"] == "supported" for r in rows),
                     early_brier=average("early_brier"), own_brier=average("baseline_brier"), brier=average("brier"))
    if arm in COSTS:
        scorecard.update(native_supported=sum(r["native_supported"] for r in rows),
                         native_new_supported=sum(r["new"] and r["native_supported"] for r in rows),
                         native_brier=average("native_brier"), native_own_brier=average("native_own_brier"))
    return scorecard


def evaluate(seeds=200, start_seed=0):
    if seeds < 1 or start_seed < 0:
        raise ValueError("Use at least one seed and a nonnegative starting seed")
    scenarios, paired = {}, {}
    for name in SCENARIOS:
        trials = [trial(*sample(seed, name)) for seed in range(start_seed, start_seed + seeds)]
        scenarios[name] = dict(continuous_goals_by_192=sum(at is not None and at <= AT for _, at in trials),
                               continuous_goals_by_256=sum(at is not None for _, at in trials),
                               **{arm: summarize(trials, arm) for arm in ARMS})
        if name in ("stable", "emerging_05", "relearn"):
            paired[name] = trials
    for name in ("emerging_05", "relearn"):
        for arm in ARMS:
            scenarios[name][arm]["quiet_to_new"] = sum(
                before[arm] is None and after[arm] is not None and after[arm]["new"]
                for (before, _), (after, _) in zip(paired["stable"], paired[name], strict=True))
    return dict(start_seed=start_seed, streams_per_scenario=seeds, costs=COSTS, scenarios=scenarios,
                design="Eight flags, 256 events per stream. All except iid have a perfect rule. "
                       "A second rule with 5% flips starts at 2 (stable), 65 (emerging_05) or "
                       "129 (late). Emerging_15 uses 15% flips from 65. Relearn matches stable "
                       "with its second sign reversed through 64. Reversal matches emerging_05 "
                       "with its second sign reversed after 192.",
                scoring="Seeds shared across scenarios. One decision at 192. Snapshot starts goals at "
                        "129. Skip_known excludes all ordered pairs qualifying at 64, regardless of "
                        "sign. Surprise picks the worst old prediction. Continuous goals counts "
                        "support for the emerging edge "
                        "by each boundary. Quiet_to_new counts silence on stable and a correct new "
                        "choice on emerging_05 or relearn with the same seed. New and familiar count "
                        "signed choices at event 192. "
                        "All arms refit on batch 3 for common support and Brier on batch 4. Early uses "
                        "the same edge fit on batch 1. Own uses the target itself fit on batch 3. "
                        "Native progress measures the actual policy with frozen batch-2 forecasts. "
                        "Means cover all asks including wrong choices and exclude silence.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=200)
    parser.add_argument("--start-seed", type=int, default=0)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.seeds, args.start_seed), indent=2))


if __name__ == "__main__":
    main()
