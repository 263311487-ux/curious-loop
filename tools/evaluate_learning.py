"""One query per task. Only the value of querying a topic can persist across tasks."""

import argparse
from functools import cache
from itertools import product
import json
from random import Random
from statistics import mean, stdev
from typing import NamedTuple

from curious import drive


SEEDS, ROUNDS, COST = 50, 32, 0.04
FEEDBACK, TEST = 8, 16
TOPICS = ("oak", "elm")
SCENARIOS = ("stable", "swap", "noise_only", "random_roles")
POLICIES = ("passive", "drive", "adaptive", "shuffled")

# Both explanations agree in the history and disagree everywhere else.
# Four nuisance flags make all contexts distinct within each topic and task.
EXTRAS = tuple(product((False, True), repeat=4))
CONFLICT = [(a, not a, *bits) for a in (False, True) for bits in EXTRAS]
CHECK = CONFLICT[0]


def context(bits):
    return dict(zip("abcdef", bits, strict=True))


def history():
    rows = []
    for topic in TOPICS:
        for bits in EXTRAS:
            a = bool(sum(bits) % 2)
            rows.append(dict(topic=topic, context=context((a, a, *bits)), outcome=a))
    return rows


@cache
def forecasts(chosen=None, answer=None):
    """Only five possible histories. Cache predictions, never test outcomes."""
    rows = history()
    if chosen is not None:
        rows.append(dict(topic=chosen, context=context(CHECK), outcome=answer))
    return {(topic, x): drive.predict(rows, topic, context(x))
            for topic in TOPICS for x in CONFLICT[1:]}


class Task(NamedTuple):
    order: list
    useful: str | None
    answers: dict
    feedback: dict
    test: dict
    flip_credit: bool


def sample(seed, scenario, rounds=ROUNDS):
    """Freeze both potential answers and two disjoint batches before selection."""
    if scenario not in SCENARIOS or rounds < 4 or rounds % 4:
        raise ValueError("Use a known scenario and a positive multiple of four rounds")
    rng = Random(seed)
    first = rng.randrange(2)
    tasks = []
    for t in range(rounds):
        role = rng.randrange(2)
        useful = {"stable": TOPICS[first], "swap": TOPICS[first ^ (t >= rounds // 2)],
                  "noise_only": None, "random_roles": TOPICS[role]}[scenario]
        order = rng.sample(TOPICS, 2)
        answers, feedback, test = {}, {}, {}
        for topic in TOPICS:
            # The local rule is redrawn each task, even for a stable useful topic.
            key = rng.randrange(2)
            fresh = rng.sample(CONFLICT[1:], FEEDBACK + TEST)
            rows = []
            for x in [CHECK, *fresh]:
                p = (0.95 if x[key] else 0.05) if useful == topic else 0.5
                rows.append((x, rng.random() < p))
            answers[topic] = rows[0][1]
            feedback[topic] = rows[1:1 + FEEDBACK]
            test[topic] = rows[1 + FEEDBACK:]
        tasks.append(Task(order, useful, answers, feedback, test, rng.choice((True, False))))
    return tasks


def run(tasks, policy):
    if policy not in POLICIES:
        raise ValueError(policy)
    lessons, hits, losses = [], [], []
    before = forecasts()
    for t, task in enumerate(tasks, 1):
        chosen, after = None, before
        if policy != "passive":
            offers = [dict(topic=k, context=context(CHECK), cost=COST) for k in task.order]
            options = {} if policy == "drive" else dict(experience=dict(round=t, lessons=lessons[-64:]))
            decision = drive.decide(history(), offers, budget=COST, **options)
            if decision["action"] == "check":
                chosen = task.order[decision["index"]]
                after = forecasts(chosen, task.answers[chosen])
                # Ablation permutes attribution independently each round. Both
                # the feedback and the final score still use the actual query.
                credit = chosen
                if policy == "shuffled" and task.flip_credit:
                    credit = TOPICS[1 - TOPICS.index(chosen)]
                samples = [dict(id=f"s{t}_{i}", before=before[chosen, x],
                                after=after[chosen, x], outcome=y)
                           for i, (x, y) in enumerate(task.feedback[chosen], 1)]
                lessons.append(dict(round=t, topic=credit, check_id=f"c{t}", samples=samples))
        hits.append(chosen is not None and chosen == task.useful)
        losses.append(mean((after[k, x] - y) ** 2 for k in TOPICS for x, y in task.test[k]))
    return dict(brier=mean(losses), queries=len(lessons), hits=hits)


def summarize(runs, policy):
    rows = [r[policy] for r in runs]
    total = sum(r["queries"] for r in rows)
    hits = sum(sum(r["hits"]) for r in rows)
    width = len(rows[0]["hits"]) // 4
    quarters = [mean(hit for r in rows for hit in r["hits"][i:i + width])
                for i in range(0, 4 * width, width)]
    gains = [r["drive"]["brier"] - r[policy]["brier"] for r in runs]
    return dict(brier=mean(r["brier"] for r in rows), queries=total / len(rows),
                spent=COST * total / len(rows), useful_per_query=hits / total if total else None,
                useful_per_round_by_quarter=quarters, brier_reduction_vs_drive=mean(gains),
                paired_se=stdev(gains) / len(runs) ** 0.5 if len(runs) > 1 else None)


def evaluate(seeds=SEEDS, rounds=ROUNDS):
    if seeds < 1:
        raise ValueError("Use at least one seed")
    results = {}
    for scenario in SCENARIOS:
        runs = []
        for seed in range(seeds):
            tasks = sample(seed, scenario, rounds)
            runs.append({policy: run(tasks, policy) for policy in POLICIES})
        results[scenario] = {policy: summarize(runs, policy) for policy in POLICIES}
    return dict(seeds=seeds, rounds=rounds, swap_after=rounds // 2,
                budget_per_round=COST, feedback_per_check=FEEDBACK, test_per_topic=TEST,
                drive_ties="random candidate order", paired_unit="one sequence per seed",
                means=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=SEEDS)
    parser.add_argument("--rounds", type=int, default=ROUNDS)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.seeds, args.rounds), indent=2))


if __name__ == "__main__":
    main()
