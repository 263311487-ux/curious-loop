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


def _window(scenario, offset):
    """Return the length of the common prefix and the last affected event (one-based)."""
    if scenario not in SCENARIOS:
        raise ValueError(scenario)
    if type(offset) is not int or not 0 <= offset < BLOCK:
        raise ValueError("Use an integer offset from 0 through 15")
    prefix = HISTORY + offset
    return prefix, {"single": prefix + 1, "burst": prefix + BLOCK}.get(scenario, EVENTS)


def sample(seed, scenario, offset=0):
    """Only the generator and scorer know which two fields to track."""
    prefix, last = _window(scenario, offset)
    rng = Random(seed)
    left, right = rng.sample(FIELDS, 2)
    events = []
    for at in range(1, EVENTS + 1):
        # Consume the same random draws even when no relation is planted.
        facts = {key: rng.random() < 0.5 for key in FIELDS}
        draw = rng.random()
        if scenario != "independent":
            changed = prefix < at <= last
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


def summarize(trials, scenario, *, review, offset=0):
    """Count streams, never individual tests. Measure latency on timely pair hits only."""
    prefix, last = _window(scenario, offset)
    end = ((last + BLOCK - 1) // BLOCK) * BLOCK
    counts = dict(asked=0, before_change=0, on_pair=0, picked_pair=0)
    if review:
        counts.update(predictions_met=0, persisted_pair=0, pending=0,
                      verdicts=dict(persisted=0, not_repeated=0, insufficient=0))
    delays = []
    for pair, updates in trials:
        if not updates:
            continue
        if [u["action"] for u in updates] not in (["ask"], ["ask", "review"]):
            raise ValueError("Expected at most one question and one follow-up")
        ask = updates[0]
        at = ask["at"]
        matched = pair is not None and sorted(ask["fields"]) == sorted(pair)
        hit = matched and scenario in AFTER and prefix < at <= end
        counts["asked"] += 1
        counts["before_change"] += int(at <= prefix)
        counts["on_pair"] += int(matched)
        if hit:
            counts["picked_pair"] += 1
            delays.append(at - prefix)
        if review:
            if len(updates) == 1:
                counts["pending"] += 1
                continue
            verdict = updates[1]["verdict"]
            counts["predictions_met"] += int(updates[1]["prediction_met"])
            counts["verdicts"][verdict] += 1
            counts["persisted_pair"] += int(hit and verdict == "persisted")
    counts["median_delay_events"] = median(delays) if delays else None
    return counts


def evaluate(seeds=SEEDS, offset=0):
    from curious.watch import watch

    if seeds < 1:
        raise ValueError("Use at least one seed")
    prefix, _ = _window("burst", offset)
    report = dict(seeds=seeds, events=EVENTS, columns=len(FIELDS), offset=offset, change_at=prefix + 1,
                  historical_agreement=AGREEMENT, changed_agreement=AFTER,
                  burst_events=BLOCK, single_events=1,
                  scoring=f"before_change counts asks through event {prefix} in every scenario. "
                          "on_pair includes early asks. picked_pair requires a change and the "
                          f"correct pair from event {prefix + 1} through the end of the last "
                          "affected 16-event block, inclusive. For lasting changes the cutoff "
                          "is event 512. persisted_pair and median delay "
                          f"(events consumed since {prefix}) refer only to picked_pair. "
                          "predictions_met counts all reviews meeting the numerical prediction, "
                          "including those with an insufficient verdict.",
                  baseline="At least 90% agreement in the first 32 events. Ask once at the "
                           "first mismatch of the strongest pair after 64 events. No review.")
    for scenario in SCENARIOS:
        observed, baseline = [], []
        for seed in range(seeds):
            events, pair = sample(seed, scenario, offset)
            baseline.append((pair, first_exception(events)))
            observed.append((pair, watch(events)["updates"]))
        report[scenario] = dict(watch=summarize(observed, scenario, review=True, offset=offset),
                                first_exception=summarize(baseline, scenario, review=False, offset=offset))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=SEEDS)
    parser.add_argument("--offset", type=int, default=0, choices=range(BLOCK),
                        help="Start the change this many events after event 193 (default 0)")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.seeds, args.offset), indent=2))


if __name__ == "__main__":
    main()
