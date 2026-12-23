"""Compare watch with a first-exception rule on paired synthetic event streams."""

import argparse
from itertools import combinations
import json
from random import Random
from statistics import median


SEEDS = 200
FIELDS = tuple(f"x{i}" for i in range(8))
EVENTS, HISTORY, BLOCK = 512, 192, 16
AGREEMENT = 0.95
AFTER = {"single": 0.0, "burst": 0.05, "reversal": 0.05, "randomized": 0.5, "weakened": 0.75}
SCENARIOS = ("independent", "stable", *AFTER)


def sample(seed, scenario):
    """Only the generator and scorer know which two fields to track."""
    if scenario not in SCENARIOS:
        raise ValueError(scenario)
    rng = Random(seed)
    left, right = rng.sample(FIELDS, 2)
    duration = {"single": 1, "burst": BLOCK}.get(scenario, EVENTS - HISTORY)
    events = []
    for at in range(1, EVENTS + 1):
        # Consume the same random draws even when no relation is planted.
        facts = {key: rng.random() < 0.5 for key in FIELDS}
        draw = rng.random()
        if scenario != "independent":
            changed = HISTORY < at <= HISTORY + duration
            p = AFTER.get(scenario, AGREEMENT) if changed else AGREEMENT
            facts[right] = facts[left] if draw < p else not facts[left]
        events.append(dict(id=f"e{at}", facts=facts))
    return events, None if scenario == "independent" else (left, right)


def first_exception(events):
    """Learn one pair from the first 32 events, then ask at the first mismatch after 64."""
    def matches(pair):
        a, b = pair
        return sum(e["facts"][a] == e["facts"][b] for e in events[:32])

    pair = max(combinations(FIELDS, 2), key=matches)
    if matches(pair) / 32 < 0.9:
        return []
    a, b = pair
    for at, event in enumerate(events[64:], 65):
        if event["facts"][a] != event["facts"][b]:
            return [dict(action="ask", at=at, fields=list(pair))]
    return []


def summarize(trials, scenario, *, review):
    """Count streams, never individual tests. Measure latency on timely pair hits only."""
    counts = dict(asked=0, before_change=0, on_pair=0, picked_pair=0)
    if review:
        counts.update(persisted_pair=0, pending=0,
                      verdicts=dict(persisted=0, not_repeated=0, insufficient=0))
    end = HISTORY + BLOCK if scenario in ("single", "burst") else EVENTS
    delays = []
    for pair, updates in trials:
        if not updates:
            continue
        if [u["action"] for u in updates] not in (["ask"], ["ask", "review"]):
            raise ValueError("Expected at most one question and one follow-up")
        ask = updates[0]
        at = ask["at"]
        matched = pair is not None and sorted(ask["fields"]) == sorted(pair)
        hit = matched and scenario in AFTER and HISTORY < at <= end
        counts["asked"] += 1
        counts["before_change"] += int(at <= HISTORY)
        counts["on_pair"] += int(matched)
        if hit:
            counts["picked_pair"] += 1
            delays.append(at - HISTORY)
        if review:
            if len(updates) == 1:
                counts["pending"] += 1
                continue
            verdict = updates[1]["verdict"]
            counts["verdicts"][verdict] += 1
            counts["persisted_pair"] += int(hit and verdict == "persisted")
    counts["median_delay_events"] = median(delays) if delays else None
    return counts


def evaluate(seeds=SEEDS):
    from curious.watch import watch

    if seeds < 1:
        raise ValueError("Use at least one seed")
    report = dict(seeds=seeds, events=EVENTS, columns=len(FIELDS), change_at=HISTORY + 1,
                  historical_agreement=AGREEMENT, changed_agreement=AFTER,
                  burst_events=BLOCK, single_events=1,
                  scoring="before_change counts asks through event 192 in every scenario. "
                          "on_pair includes early asks. picked_pair requires a change and the "
                          "correct pair from event 193 through 208 for single and burst, or "
                          "through 512 for lasting changes. persisted_pair and median delay "
                          "(events consumed since 192) refer only to picked_pair.",
                  baseline="At least 90% agreement in the first 32 events. Ask once at the "
                           "first mismatch of the strongest pair after 64 events. No review.")
    for scenario in SCENARIOS:
        observed, baseline = [], []
        for seed in range(seeds):
            events, pair = sample(seed, scenario)
            baseline.append((pair, first_exception(events)))
            observed.append((pair, watch(events)["updates"]))
        report[scenario] = dict(watch=summarize(observed, scenario, review=True),
                                first_exception=summarize(baseline, scenario, review=False))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=SEEDS)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.seeds), indent=2))


if __name__ == "__main__":
    main()
