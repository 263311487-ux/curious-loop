"""One invented experiment versus one random unseen experiment and no experiment."""

import argparse
from itertools import product
import json
from random import Random
from statistics import mean
from typing import NamedTuple

from curious import drive


SEEDS = 100
FIELDS = "abcdefg"
RESULTS = ("oak", "elm", "ash")
SCENARIOS = ("single", "and", "or", "noise")
POLICIES = ("passive", "random", "gap")
SPACE = tuple(product((False, True), repeat=len(FIELDS)))


class Trial(NamedTuple):
    records: list
    pair: tuple
    target: str | None
    answers: dict
    holdout: list


def short_noise(seed):
    """Stress the minimum history and maximum schema, including a duplicated signal."""
    rng = Random(seed)
    rows = []
    for i in range(16):
        x = bool(i % 2)
        conditions = dict(a=x, b=x, **{f"c{j}": rng.random() < 0.5 for j in range(6)})
        results = {f"y{j}": rng.random() < 0.5 for j in range(8)}
        rows.append(dict(id=f"run{i}", conditions=conditions, results=results))
    return rows


def sample(seed, scenario):
    """The single-flag, AND and OR worlds have exactly the same history."""
    if scenario not in SCENARIOS:
        raise ValueError(scenario)
    rng = Random(seed)
    a, b = rng.sample(FIELDS, 2)
    target = rng.choice(RESULTS)
    if scenario == "noise":
        target = None

    def context(bits):
        return dict(zip(FIELDS, bits, strict=True))

    def record(key, bits):
        x = context(bits)
        signal = {"and": x[a] and x[b], "or": x[a] or x[b]}.get(scenario, x[a])
        p = 0.95 if signal else 0.05
        outcomes = {k: rng.random() < (p if k == target else 0.5) for k in RESULTS}
        return dict(id=key, conditions=x, results=outcomes)

    groups = {(u, v): [] for u, v in product((False, True), repeat=2)}
    for bits in SPACE:
        x = context(bits)
        groups[x[a], x[b]].append(bits)
    past = rng.sample(groups[False, False], 16) + rng.sample(groups[True, True], 16)
    rng.shuffle(past)
    history = [record(f"past_{i}", x) for i, x in enumerate(past)]
    answers = {x: record(f"check_{i}", x) for i, x in enumerate(SPACE) if x not in past}
    # New draws, even when a configuration repeats. Each pair setting is equally represented.
    fresh = [x for group in groups.values() for x in rng.sample(group, 4)]
    holdout = [record(f"test_{i}", x) for i, x in enumerate(fresh)]
    return Trial(history, (a, b), target, answers, holdout)


def choose(records, policy, seed):
    """No access to answer keys, latent roles or test cases."""
    if policy == "passive":
        return None
    if policy == "random":
        seen = {tuple(r["conditions"][k] for k in FIELDS) for r in records}
        rng = Random(f"random-check-{seed}")
        bits = rng.choice([x for x in SPACE if x not in seen])
        return rng.choice(RESULTS), dict(zip(FIELDS, bits, strict=True))
    if policy != "gap":
        raise ValueError(policy)
    from curious.gap import gap

    return _proposed(gap(records))


def _proposed(decision):
    if decision["action"] == "stop":
        return None
    if decision["action"] != "propose":
        raise ValueError("Expected one proposal or stop")
    return decision["target"], decision["conditions"]


def _score(trial, choice, proposal=None):
    """A proposal, if supplied, is frozen before any policy sees a new label."""
    history = trial.records.copy()
    a, b = trial.pair
    correct = split = False
    if choice is not None:
        target, x = choice
        if target not in RESULTS or set(x) != set(FIELDS) or any(type(v) is not bool for v in x.values()):
            raise ValueError("Invalid target or conditions")
        bits = tuple(x[k] for k in FIELDS)
        if bits not in trial.answers:
            raise ValueError("Expected an unseen setting")
        # Each policy gets every result from its one experiment, regardless of the question.
        history.append(trial.answers[bits])
        correct = target == trial.target
        split = x[a] != x[b]
    errors = {}
    for topic in RESULTS:
        observations = [dict(topic=topic, context=r["conditions"], outcome=r["results"][topic])
                        for r in history]
        errors[topic] = [(drive.predict(observations, topic, r["conditions"]) - r["results"][topic]) ** 2
                         for r in trial.holdout]

    def measures():
        result = dict(brier=mean(e for losses in errors.values() for e in losses), asked=int(choice is not None))
        if trial.target is not None:
            losses = errors[trial.target]
            conflict = [e for e, r in zip(losses, trial.holdout, strict=True)
                        if r["conditions"][a] != r["conditions"][b]]
            result.update(target_brier=mean(losses), conflict_brier=mean(conflict),
                          right_target=int(correct), split_pair=int(split), hit=int(correct and split))
        return result

    original = measures()
    if proposal is None or proposal["action"] == "stop":
        return original, original
    from curious.gap import pair_predictor

    # Change only the proposed result, even if it is not the planted one.
    forecast = pair_predictor(history, proposal)
    topic = proposal["target"]
    errors[topic] = [(forecast(r["conditions"]) - r["results"][topic]) ** 2 for r in trial.holdout]
    return original, measures()


def run(trial, policy, seed):
    choice = choose(trial.records, policy, seed)
    return _score(trial, choice)[0]


def compare(trial, seed):
    from curious.gap import gap

    proposal = gap(trial.records)
    choices = {p: _proposed(proposal) if p == "gap" else choose(trial.records, p, seed) for p in POLICIES}
    original, expanded = {}, {}
    for policy, choice in choices.items():
        original[policy], expanded[policy] = _score(trial, choice, proposal)
    return original, expanded


def summarize(runs, policy):
    scores = [r[policy] for r in runs]
    asked = sum(s["asked"] for s in scores)
    report = dict(asked=asked, ask_rate=asked / len(runs), brier=mean(s["brier"] for s in scores))
    if "hit" in scores[0]:
        for k in ("right_target", "split_pair", "hit"):
            report[k] = sum(s[k] for s in scores)
        report["missed"] = len(runs) - report["hit"]
        for k in ("target_brier", "conflict_brier"):
            report[k] = mean(s[k] for s in scores)
        gains = [r["passive"]["conflict_brier"] - r[policy]["conflict_brier"] for r in runs]
        report["conflict_vs_passive"] = dict(better=sum(g > 0 for g in gains),
                                            tied=gains.count(0), worse=sum(g < 0 for g in gains))
    return report


def evaluate(seeds=SEEDS, start_seed=0):
    if seeds < 1 or start_seed < 0:
        raise ValueError("Use at least one seed and a nonnegative starting seed")
    report = dict(seeds=seeds, start_seed=start_seed, history=32, fields=len(FIELDS),
                  results=len(RESULTS), query_limit=1, unseen=96, test_cases=16, four_rules={},
                  scoring="One check reveals all results. Random picks a uniform unseen setting and "
                          "a uniform result. Hit requires both the planted result and different values "
                          "of the hidden pair. Missed includes abstentions. Brier averages fresh cases "
                          "across all results. Conflict Brier uses the planted result on the eight "
                          "fresh cases where the pair differs. Test outcomes are drawn independently "
                          "even if settings repeat. Lower is better. In four_rules all policies "
                          "share the proposal frozen on history alone. Only its proposed result "
                          "uses the four-rule predictor. Without a proposal all forecasts stay unchanged.")
    for scenario in SCENARIOS:
        runs, expanded = [], []
        for seed in range(start_seed, start_seed + seeds):
            original, four = compare(sample(seed, scenario), seed)
            runs.append(original)
            expanded.append(four)
        report[scenario] = {policy: summarize(runs, policy) for policy in POLICIES}
        report["four_rules"][scenario] = {policy: summarize(expanded, policy) for policy in POLICIES}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=SEEDS)
    parser.add_argument("--start-seed", type=int, default=0)
    parser.add_argument("--short-noise", action="store_true", help="16 rows, 8 flags and 8 random results")
    args = parser.parse_args()
    if args.short_noise:
        from curious.gap import gap

        if args.seeds < 1 or args.start_seed < 0:
            parser.error("Use at least one seed and a nonnegative starting seed")
        seeds = range(args.start_seed, args.start_seed + args.seeds)
        asked = sum(gap(short_noise(seed))["action"] == "propose" for seed in seeds)
        print(json.dumps(dict(start_seed=args.start_seed, seeds=args.seeds, asked=asked)))
        return
    print(json.dumps(evaluate(args.seeds, args.start_seed), indent=2))


if __name__ == "__main__":
    main()
