"""Measure follow-up questions and the separate value of a second verified result."""

import argparse
import json
from random import Random
from statistics import mean

from curious.gap import gap, pair_predictor


SEEDS = 200
RULES = ("cache", "batch", "either", "both")
FLIPS = (0.05, 0.20)
TEST_CASES = 32
FIRST = dict(cache=True, batch=False)
SECOND = dict(cache=False, batch=True)


def sample(seed, rule, flip):
    """Only the two split checks and fresh holdouts are noisy."""
    rng = Random(f"trail-{rule}-{flip}-{seed}")

    def record(key, x, outcome):
        return dict(id=key, conditions=x.copy(), results=dict(fast=outcome))

    def draw(key, x):
        signal = {"cache": x["cache"], "batch": x["batch"],
                  "either": any(x.values()), "both": all(x.values())}[rule]
        return record(key, x, signal != (rng.random() < flip))

    history = [record(f"job_{i}", dict(cache=v, batch=v), v)
               for i, v in enumerate([False, True] * 8)]
    extra = record("extra", dict(cache=True, batch=True), True)
    turns = [dict(records=history), dict(records=[history[-1], extra]),
             dict(records=[draw("first", FIRST)]), dict(records=[draw("second", SECOND)])]
    holdout = [draw(f"test_{i}", x) for i, x in enumerate([FIRST, SECOND] * (TEST_CASES // 2))]
    return turns, holdout


def _asks(decision, action, conditions):
    return (decision["action"] == action and decision.get("target") == "fast"
            and decision.get("conditions") == conditions)


def compare(turns, holdout, rule):
    """Give both selectors the same evidence stream regardless of what they request."""
    from curious.trail import trail

    seen, histories, updates = {}, [], []
    for i, turn in enumerate(turns):
        seen.update((r["id"], r) for r in turn["records"])
        histories.append(list(seen.values()))
        updates.append(trail(turns[:i + 1]))
    reruns = [gap(history) for history in histories]

    # Freeze the pair before either split result arrives. Only the last row changes.
    def brier(rows):
        forecast = pair_predictor(rows, reruns[0])
        return mean((forecast(r["conditions"]) - r["results"]["fast"]) ** 2 for r in holdout)

    review = updates[3]["action"] == "review"
    return dict(one_brier=brier(histories[2]), two_brier=brier(histories[3]),
                trail_ask=_asks(updates[0], "ask", FIRST),
                trail_quiet=updates[1]["action"] == "quiet",
                trail_follow=_asks(updates[2], "follow", SECOND),
                gap_repeat=_asks(reruns[1], "propose", FIRST),
                gap_follow=_asks(reruns[2], "propose", SECOND),
                reviews=review, leader_hits=review and updates[3]["leader"] == rule)


def summarize(runs):
    counts = {key: sum(r[key] for r in runs) for key in
              ("trail_ask", "trail_quiet", "trail_follow", "gap_repeat", "gap_follow", "reviews", "leader_hits")}
    return dict(trials=len(runs), **counts,
                trail_follow_rate=counts["trail_follow"] / len(runs),
                gap_follow_rate=counts["gap_follow"] / len(runs),
                one_brier=mean(r["one_brier"] for r in runs),
                two_brier=mean(r["two_brier"] for r in runs))


def evaluate(seeds=SEEDS, start_seed=0):
    if seeds < 1 or start_seed < 0:
        raise ValueError("Use at least one seed and a nonnegative starting seed")
    report = dict(seeds_per_rule=seeds, start_seed=start_seed, test_cases=TEST_CASES,
                  scoring="Sixteen clean rows, a replay plus one clean row, then two split checks. "
                          "Every check and holdout label flips independently at the given rate. "
                          "Follow rates count batch-only requests after cache-only evidence. "
                          "Gap reruns on all unique records each turn. Both selectors receive both "
                          "checks unconditionally. Leader hits count correct final trail reviews. "
                          "Brier compares one vs two supplied checks using the same four-rule "
                          "predictor (5% error model) on fresh, balanced split cases. Lower is better. "
                          "This isolates extra evidence. No generic memory baseline is tested.")
    for flip in FLIPS:
        per_rule, all_runs = {}, []
        for rule in RULES:
            runs = [compare(*sample(seed, rule, flip), rule)
                    for seed in range(start_seed, start_seed + seeds)]
            per_rule[rule] = summarize(runs)
            all_runs.extend(runs)
        report[f"{flip:.0%}"] = dict(overall=summarize(all_runs), by_rule=per_rule)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=SEEDS)
    parser.add_argument("--start-seed", type=int, default=0)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.seeds, args.start_seed), indent=2))


if __name__ == "__main__":
    main()
