"""Compare observation policies on synthetic data or replay published SWE-bench results."""

import argparse
from csv import DictReader
from importlib.resources import files
from itertools import product
import json
from random import Random
from statistics import mean
from typing import NamedTuple

from curious import drive


SEEDS = 100
LIMIT = 6
COST = 0.04
POLICIES = ("passive", "random", "entropy", "drive")


class Trial(NamedTuple):
    history: list
    pool: list
    holdout: list
    noise_topics: set
    diagnostic: list


def sample(seed, noise_only=False):
    """Draw labels once per seed, before any policy acts. Topic names have random roles."""
    rng = Random(seed)
    topics = ("oak", "pine", "elm")
    known, unresolved, noise = rng.sample(topics, 3)
    trial = Trial([], [], [], set(topics) if noise_only else {noise}, [])
    for topic in topics:
        keys = "abcdef"
        target, alias = rng.sample(keys, 2)
        invert = rng.choice((False, True))
        contexts = [dict(zip(keys, bits)) for bits in product((False, True), repeat=len(keys))]
        # Only the unresolved topic has two indistinguishable features in its history.
        eligible = [c for c in contexts if topic != unresolved or c[target] == c[alias]]
        past = rng.sample(eligible, 16)
        fresh = rng.sample([c for c in contexts if c not in past], 24)
        for rows, group in ((trial.history, past), (trial.pool, fresh[:12]), (trial.holdout, fresh[12:])):
            for context in group:
                probability = 0.95 if context[target] ^ invert else 0.05
                if topic in trial.noise_topics:
                    probability = 0.5
                row = dict(topic=topic, context=context, outcome=rng.random() < probability)
                rows.append(row)
                if (rows is trial.pool and topic == unresolved and not noise_only
                        and context[target] != context[alias]):
                    trial.diagnostic.append(row)
    rng.shuffle(trial.pool)
    return trial


def run(trial, policy, seed):
    history = trial.history.copy()
    pool = trial.pool.copy()
    rng = Random(f"selection-{seed}")
    picked = []
    while policy != "passive" and len(picked) < LIMIT:
        if policy == "random":
            index = rng.randrange(len(pool))
        elif policy == "entropy":
            # For a binary event, maximum predictive entropy is closest to p = 1/2.
            def distance(i):
                row = pool[i]
                return abs(drive.predict(history, row["topic"], row["context"]) - 0.5)

            index = min(range(len(pool)), key=distance)
        elif policy == "drive":
            candidates = [dict(topic=r["topic"], context=r["context"], cost=COST) for r in pool]
            decision = drive.decide(history, candidates, budget=(LIMIT - len(picked)) * COST)
            if decision["action"] == "stop":
                break
            index = decision["index"]
        else:
            raise ValueError(policy)
        picked.append(pool.pop(index))
        history.append(picked[-1])

    brier = mean((drive.predict(history, r["topic"], r["context"]) - r["outcome"]) ** 2
                 for r in trial.holdout)
    return dict(brier=brier, queries=len(picked), spent=len(picked) * COST,
                diagnostic=sum(r in trial.diagnostic for r in picked),
                noise=sum(r["topic"] in trial.noise_topics for r in picked))


def evaluate(seeds=SEEDS):
    results = {}
    for scenario in ("mixed", "noise_only"):
        runs = {policy: [] for policy in POLICIES}
        for seed in range(seeds):
            trial = sample(seed, scenario == "noise_only")
            for policy in POLICIES:
                runs[policy].append(run(trial, policy, seed))
        results[scenario] = {
            policy: {key: mean(row[key] for row in rows) for key in rows[0]}
            for policy, rows in runs.items()
        }
    return dict(seeds=seeds, query_limit=LIMIT, unit_cost=COST, means=results)


def evaluate_paired(seeds=50):
    """Predict B from repository and A. All policies see the same split per seed."""
    source = files("curious").joinpath("data").joinpath("swebench.csv")
    with source.open(encoding="utf8", newline="") as stream:
        raw = list(DictReader(stream))
    if (len(raw) != 500 or len({r["task"] for r in raw}) != 500
            or any(r[key] not in {"0", "1"} for r in raw for key in ("before", "after"))):
        raise ValueError("Expected 500 unique SWE-bench tasks with binary outcomes")
    topics = {name: f"repo_{i}" for i, name in enumerate(sorted({r["group"] for r in raw}))}
    rows = [dict(topic=topics[r["group"]], context={"A": r["before"] == "1"}, outcome=r["after"] == "1")
            for r in raw]
    runs = []
    for seed in range(seeds):
        shuffled = rows.copy()
        Random(seed).shuffle(shuffled)
        trial = Trial(shuffled[:250], shuffled[250:300], shuffled[300:], set(), [])
        runs.append({policy: run(trial, policy, seed) for policy in POLICIES})

    means, versus_passive = {}, {}
    for policy in POLICIES:
        means[policy] = {key: mean(r[policy][key] for r in runs) for key in ("brier", "queries", "spent")}
        gains = [r["passive"]["brier"] - r[policy]["brier"] for r in runs]
        versus_passive[policy] = dict(wins=sum(g > 0 for g in gains), ties=gains.count(0),
                                      losses=sum(g < 0 for g in gains))
    return dict(seeds=seeds, query_limit=LIMIT, unit_cost=COST, means=means, versus_passive=versus_passive,
                split=dict(history=250, candidates=50, holdout=200))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--paired", action="store_true", help="Replay the bundled SWE-bench Verified A/B outcomes")
    args = parser.parse_args()
    report = evaluate_paired() if args.paired else evaluate()
    if args.json:
        print(json.dumps(report, indent=2))
        return
    if args.paired:
        print(f"SWE-bench Verified replay over seeds 0..{report['seeds'] - 1}. Up to {LIMIT} queries at {COST} each.")
        print("Predict B from repository and A. Each shuffle uses 250 history, 50 candidates and 200 held-out tasks.")
        print("Means across repeated splits of the same 500 tasks. A win means lower Brier than passive on that split.")
        print(f"{'policy':8} {'Brier':>9} {'queries':>8} {'spent':>8} {'wins':>6} {'ties':>6} {'losses':>7}")
        for policy, row in report["means"].items():
            counts = report["versus_passive"][policy]
            print(f"{policy:8} {row['brier']:9.6f} {row['queries']:8.2f} {row['spent']:8.4f}"
                  f" {counts['wins']:6} {counts['ties']:6} {counts['losses']:7}")
        return
    print(f"Synthetic means over seeds 0..{SEEDS - 1}. Up to {LIMIT} queries at {COST} each.")
    print("Lower held-out Brier is better. Diagnostic queries separate the two confounded features.")
    print("Noise counts queries on fair coins. All policies share the same predictor and examples.")
    print(f"{'scenario':12} {'policy':8} {'Brier':>8} {'queries':>8} {'spent':>8} {'diagnostic':>11} {'noise':>7}")
    for scenario, means in report["means"].items():
        for policy, row in means.items():
            print(f"{scenario:12} {policy:8} {row['brier']:8.5f} {row['queries']:8.2f}"
                  f" {row['spent']:8.4f} {row['diagnostic']:11.2f} {row['noise']:7.2f}")


if __name__ == "__main__":
    main()
