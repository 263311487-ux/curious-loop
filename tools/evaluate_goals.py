"""Evaluate self-selected next-event questions on continuous synthetic streams."""

import argparse
import json
from random import Random
from statistics import mean

from curious.goals import goals


SEEDS = 200
EVENTS = 512
BLOCK = 64
FIELDS = tuple(f"x{i}" for i in range(8))
CONTROLS = ("independent", "persistence", "trend", "calendar")
FLIPS = {"steady_05": 0.05, "steady_20": 0.20, "switch_05": 0.05, "midstream_05": 0.05}
SCENARIOS = (*CONTROLS, *FLIPS)


def sample(seed, scenario):
    """Pair scenarios by seed. Never supply edge labels or pair boundaries to goals."""
    if scenario not in SCENARIOS:
        raise ValueError(scenario)
    rng = Random(seed)
    a, b, c, d = rng.sample(FIELDS, 4)
    first = (a, b, rng.choice(("same", "opposite")))
    second = (c, d, rng.choice(("same", "opposite")))
    # A separate generator keeps this scenario paired with the boundary-aligned run.
    switch = Random(seed + 1000000).randrange(65, 128) if scenario == "midstream_05" else BLOCK
    events = []
    for i in range(EVENTS):
        draws = {k: rng.random() for k in FIELDS}
        flip = rng.random()
        prev = events[-1]["facts"] if events else None
        facts = {k: draw < 0.5 for k, draw in draws.items()}
        if scenario == "persistence" and prev:
            facts = {k: prev[k] != (draw < 0.05) for k, draw in draws.items()}
        elif scenario == "trend":
            rate = 0.05 + 0.90 * i / (EVENTS - 1)
            facts = {k: draw < rate for k, draw in draws.items()}
        elif scenario == "calendar":
            # Two delayed readings of a common schedule, neither causes the other.
            for key, day in ((a, i), (b, i - 1)):
                facts[key] = (day % 7 in (0, 1, 2, 4)) != (draws[key] < 0.02)
        elif scenario in FLIPS and prev:
            # Every transition carries the signal, including 2->3, 4->5, ...
            replaced = scenario in ("switch_05", "midstream_05") and i >= switch
            source, target, direction = second if replaced else first
            expected = prev[source] == (direction == "same")
            facts[target] = expected != (flip < FLIPS[scenario])
        events.append(dict(id=f"e{i + 1}", facts=facts))
    if scenario in CONTROLS:
        return events, ()
    return events, (first, second) if scenario in ("switch_05", "midstream_05") else (first,)


def summarize(trials):
    """Count signed, directed matches once per stream. Score every review, even misses."""
    asked = confirmed = first_hits = supported_hits = rejected = recovered = 0
    by_256 = 0
    reviews = []
    for labels, updates in trials:
        asks = {u["at"]: (u["source"], u["target"], u["direction"]) for u in updates
                if u["action"] == "ask"}
        results = {u["asked_at"]: u for u in updates if u["action"] == "review"}
        if (asks.keys() != results.keys() or len(asks) * 2 != len(updates)
                or any(r["at"] != at + BLOCK for at, r in results.items())):
            raise ValueError("Each question needs a review one block later")
        asked += bool(asks)
        confirmed += any(u["verdict"] == "supported" for u in results.values())
        reviews.extend(results.values())
        if not labels:
            continue
        first = asks.get(BLOCK) == labels[0]
        first_hits += first
        verified = [results[at]["at"] for at, edge in asks.items()
                    if edge == labels[-1] and results[at]["verdict"] == "supported"
                    and (len(labels) == 1 or at > BLOCK)]
        supported_hits += bool(verified)
        by_256 += any(at <= 256 for at in verified)
        if len(labels) == 2 and first and results[BLOCK]["verdict"] == "rejected":
            rejected += 1
            new = BLOCK * 2
            if asks.get(new) == labels[1] and results[new]["verdict"] == "supported":
                recovered += 1
    summary = dict(streams=len(trials), asked_streams=asked, supported_streams=confirmed,
                   reviews=len(reviews),
                   supported_reviews=sum(u["verdict"] == "supported" for u in reviews),
                   baseline_brier=mean(u["baseline_brier"] for u in reviews) if reviews else None,
                   brier=mean(u["brier"] for u in reviews) if reviews else None)
    if trials and trials[0][0]:
        summary.update(first_hit=first_hits, final_edge_supported=supported_hits)
        if len(trials[0][0]) == 2:
            summary.update(first_hit_rejected=rejected, immediate_recovery=recovered,
                           final_edge_supported_by_256=by_256)
    return summary


def evaluate(seeds=SEEDS, start_seed=0):
    if seeds < 1 or start_seed < 0:
        raise ValueError("Use at least one seed and a nonnegative starting seed")
    scores = {}
    for scenario in SCENARIOS:
        trials = []
        for seed in range(start_seed, start_seed + seeds):
            events, labels = sample(seed, scenario)
            trials.append((labels, goals(events)["updates"]))
        scores[scenario] = summarize(trials)
    return dict(start_seed=start_seed, events=EVENTS, flags=len(FIELDS), flip_rates=FLIPS,
                scoring="Scenarios share seeds. Controls include 95% self-persistence, a shared "
                        "5% to 95% probability ramp and two staggered readings of a weekly calendar "
                        "with 2% independent errors. Shared time can predict without causation. "
                        "Brier means compare own-state and chosen-source forecasts on all reviews, "
                        "excluding silence. Lower is better. "
                        "Hits count streams with the correct source, target and direction. "
                        "first_hit requires an ask at 64. final_edge_supported counts support "
                        "at any review of the final planted edge asked during its regime. "
                        "switch_05 changes at event 65. midstream_05 changes at a uniform random "
                        "event from 66 through 128. immediate_recovery requires first_hit, "
                        "rejection and the new ask at 128, then support at 192.",
                scenarios=scores)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=SEEDS)
    parser.add_argument("--start-seed", type=int, default=0)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.seeds, args.start_seed), indent=2))


if __name__ == "__main__":
    main()
