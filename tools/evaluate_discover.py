"""Compare two active checks on the same hidden pool and never-queried test rows."""

import argparse
from itertools import product
import json
from math import fsum, sqrt
from random import Random
from statistics import stdev

from curious.discover import discover, predict_many

BUDGET = 2
RATES = (0.05, 0.15)
SCENARIOS = ("ambiguous", "familiar", "majority")
ARMS = ("discover", "uniform", "uncertainty", "none")
TARGETS = ("y0", "y1")
BITS = (False, True)
CORRELATED = [(a, a, c) for a, c in product(BITS, repeat=2)] * 8
FULL = list(product(BITS, repeat=3)) * 4
POOL = [(a, b, c) for (a, b), n in zip(product(BITS, repeat=2), (1, 3, 7, 1))
        for c in BITS for _ in range(n)]


def sample(seed, scenario, noise):
    """The pool and test set share frequencies but have separate outcome draws."""
    if scenario not in SCENARIOS:
        raise ValueError(scenario)
    rng = Random(seed)
    fields = rng.sample(("x0", "x1", "x2"), 3)
    signal, decoy = rng.sample(TARGETS, 2)
    rule = rng.randrange(4)
    invert = rng.choice(BITS)

    def generate(prefix, cases):
        cases = cases.copy()
        rng.shuffle(cases)
        rows = []
        for i, (a, b, c) in enumerate(cases):
            value = (a, b, a and b, a or b)[rule]
            if scenario == "majority":
                # Agrees perfectly with A and B in the noiseless training set.
                # In both disagreement regions it actually depends on C.
                value = a + b + c >= 2
            y = value ^ invert ^ (rng.random() < noise)
            results = {signal: y, decoy: rng.random() < 0.5}
            rows.append(dict(id=f"{prefix}{i}", conditions=dict(zip(fields, (a, b, c))),
                             results={k: results[k] for k in TARGETS}))
        return rows

    train = generate("r", FULL if scenario == "familiar" else CORRELATED)
    pool = generate("p", POOL)
    test = generate("t", POOL * 4)
    oracle = {(r["id"], k): v for r in pool for k, v in r["results"].items()}
    for r in pool:
        r["results"] = dict.fromkeys(TARGETS)
    return train + pool, oracle, test, decoy


def _forecasts(records, rows):
    contexts = [r["conditions"] for r in rows]
    return {(r["id"], k): p for k in TARGETS
            for r, p in zip(rows, predict_many(records, k, contexts), strict=True)}


def loss(records, test):
    """Every arm is scored on exactly the same test cells, including the decoy."""
    forecasts = _forecasts(records, test)
    errors = [(forecasts[r["id"], k] - r["results"][k]) ** 2 for r in test for k in TARGETS]
    return fsum(errors) / len(errors)


def select(arm, records, updated, answers, rng):
    """A selector only sees observed cells. Replay answers in order for discover."""
    if arm == "none":
        return None
    if arm == "discover":
        choice = discover(records, budget=BUDGET, answers=answers)
        if choice["action"] == "stop":
            return None
        return choice["id"], choice["target"]
    pool = [r for r in updated if None in r["results"].values()]
    hidden = [(r["id"], k) for r in pool for k in TARGETS if r["results"][k] is None]
    if arm == "uniform":
        return rng.choice(hidden)
    if arm == "uncertainty":
        forecasts = _forecasts(updated, pool)
        # Bernoulli entropy peaks at 0.5. Break numerical ties uniformly.
        distance = {key: abs(forecasts[key] - 0.5) for key in hidden}
        best = min(distance.values())
        return rng.choice([key for key in hidden if distance[key] <= best + 1e-12])
    raise ValueError(arm)


def run(arm, seed, records, oracle):
    """Reveal exactly the selected cells. Keep the original request unchanged."""
    rng = Random(f"checks/{seed}")
    updated = [r | dict(results=r["results"].copy()) for r in records]
    index = {r["id"]: r["results"] for r in updated}
    answers = []
    for _ in range(BUDGET):
        key = select(arm, records, updated, answers, rng)
        if key is None:
            break
        name, target = key
        if index[name][target] is not None:
            raise ValueError("Selector requested an already observed cell")
        index[name][target] = oracle[key]
        answers.append(dict(id=name, target=target, value=oracle[key]))
    return updated, answers


def compare(seed, scenario, noise):
    records, oracle, test, decoy = sample(seed, scenario, noise)
    before = loss(records, test)
    scores = {}
    for arm in ARMS:
        updated, answers = run(arm, seed, records, oracle)
        after = loss(updated, test) if answers else before
        scores[arm] = dict(checks=len(answers), decoy_checks=sum(a["target"] == decoy for a in answers),
                           brier=after, reduction=before - after)
    return scores


def summarize(rows):
    def mean(k):
        return round(fsum(r[k] for r in rows) / len(rows), 8)

    gains = [r["reduction"] for r in rows]
    return dict(mean_brier=mean("brier"), mean_reduction=mean("reduction"),
                reduction_se=round(stdev(gains) / sqrt(len(rows)), 8) if len(rows) > 1 else None,
                mean_checks=mean("checks"), mean_decoy_checks=mean("decoy_checks"),
                silent=sum(not r["checks"] for r in rows), worse=sum(g < 0 for g in gains))


def evaluate(seeds=100, start_seed=0):
    if seeds < 1 or start_seed < 0:
        raise ValueError("Use at least one seed and a nonnegative starting seed")
    scores = {}
    for rate in RATES:
        scenarios = scores[str(rate)] = {}
        for name in SCENARIOS:
            runs = [compare(i, name, rate) for i in range(start_seed, start_seed + seeds)]
            scenarios[name] = {arm: summarize([r[arm] for r in runs]) for arm in ARMS}
    return dict(start_seed=start_seed, runs_per_cell=seeds, max_checks=BUDGET, train=len(FULL),
                pool=len(POOL), test=4 * len(POOL), outcomes=len(TARGETS), scenarios=scores,
                design="32 rows with A=B and balanced C, or all eight inputs equally often in familiar. "
                       "Signal is A, B, AND or OR with random sign and independent flips, or signed "
                       "majority of A,B,C. A second outcome is an independent fair coin. Roles and "
                       "draws are paired by seed. Pool counts for AB=00,01,10,11 are 2,6,14,2 with "
                       "balanced C. Test rows use four times those counts with fresh outcomes.",
                scoring="Up to two sequential checks. Uniform samples remaining hidden cells. "
                        "Uncertainty chooses a prediction nearest 0.5 with random tie breaks. "
                        "All arms use the same predictor. Reduction is no-check minus final mean "
                        "Brier on 192 untouched test cells. SE is across paired reductions. "
                        "Worse counts negative reductions. All means include zero-check runs.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=100)
    parser.add_argument("--start-seed", type=int, default=0)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.seeds, args.start_seed), indent=2))


if __name__ == "__main__":
    main()
