"""Score repeat calibration on unseen builds, including mismatched noise rates."""

import argparse
import json
from math import sqrt
from random import Random
from statistics import mean, stdev

from curious.trail import trail
from tools.evaluate_trail import FIRST, RULES, SECOND, SEEDS, TEST_CASES, sample


START = 400
PAIRS = 32
SCENARIOS = ((0.05, 0.05), (0.20, 0.20), (0.50, 0.50), (0.05, 0.20), (0.20, 0.05))


def calibration(seed, rule, noise):
    """A separate cohort. Each pair shares a hidden bit unrelated to the test rule."""
    rng = Random(f"calibration-{rule}-{seed}-{noise}")
    rows = []
    for setting in (FIRST, SECOND):
        for _ in range(PAIRS):
            bit = rng.random() < 0.5
            for _ in range(2):
                outcome = bit != (rng.random() < noise)
                rows.append(dict(id=f"past_{len(rows)}", conditions=setting.copy(),
                                 results=dict(fast=outcome)))
    return dict(calibration=rows)


def compare(past, turns, holdout):
    """Score both settings on every trial, even when the host would stay quiet."""
    prefix = [past, *turns]
    follow = trail(prefix[:-1])
    final = trail(prefix)
    item, = final["map"]
    if item["target"] != "fast":
        raise ValueError("Unexpected comparison target")

    def key(x):
        return x["cache"], x["batch"]

    predictions = {key(c["conditions"]): c["p_true"] for c in item["comparisons"]}
    # One observation per split. The original model assumes independent 5% errors.
    checks = [t["records"][0] for t in turns[-2:]]
    fixed = {key(r["conditions"]): 0.905 if r["results"]["fast"] else 0.095 for r in checks}

    def brier(forecasts):
        return mean((forecasts[key(r["conditions"])] - r["results"]["fast"]) ** 2 for r in holdout)

    return dict(follow=follow["action"] == "follow" and follow["conditions"] == SECOND,
                review=final["action"] == "review",
                neutral_brier=brier({key(FIRST): 0.5, key(SECOND): 0.5}),
                fixed_brier=brier(fixed), calibrated_brier=brier(predictions))


def summarize(runs):
    # Holdouts in one trial share the same two forecasts. Pair differences by trial.
    differences = [r["calibrated_brier"] - r["fixed_brier"] for r in runs]
    se = stdev(differences) / sqrt(len(runs)) if len(runs) > 1 else None
    return dict(trials=len(runs), follow_rate=mean(r["follow"] for r in runs),
                review_rate=mean(r["review"] for r in runs),
                neutral_brier=mean(r["neutral_brier"] for r in runs),
                fixed_brier=mean(r["fixed_brier"] for r in runs),
                calibrated_brier=mean(r["calibrated_brier"] for r in runs),
                calibrated_minus_fixed=mean(differences), paired_se=se)


def evaluate(seeds=SEEDS, start_seed=START):
    if seeds < 1 or start_seed < 0:
        raise ValueError("Use at least one seed and a nonnegative starting seed")
    scenarios = []
    for train, test in SCENARIOS:
        all_runs, by_rule = [], {}
        for rule in RULES:
            runs = [compare(calibration(seed, rule, train), *sample(seed, rule, test))
                    for seed in range(start_seed, start_seed + seeds)]
            all_runs.extend(runs)
            by_rule[rule] = summarize(runs)
        scenarios.append(dict(calibration_noise=train, test_noise=test,
                              overall=summarize(all_runs), by_rule=by_rule))
    return dict(seeds_per_rule=seeds, start_seed=start_seed, pairs_per_setting=PAIRS,
                holdouts_per_trial=TEST_CASES, scenarios=scenarios,
                scoring="All policies receive both split observations, including on silent trials. "
                        "Follow and review rates count calibrated notifications across all trials. "
                        "Brier scores compare 0.5, the fixed 5% model and calibrated repeat forecasts "
                        "on fresh balanced cases. Lower is better. Paired standard errors use one "
                        "score difference per trial. Scenarios at the same test noise "
                        "reuse the same test streams, including holdouts.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=SEEDS)
    parser.add_argument("--start-seed", type=int, default=START)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.seeds, args.start_seed), indent=2))


if __name__ == "__main__":
    main()
