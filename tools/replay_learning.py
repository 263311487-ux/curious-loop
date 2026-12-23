"""Replay the bundled SWE-bench A/B pairs with fresh tasks in each round.

Only lessons about the value of a check carry across rounds. Repeated splits
reuse the same public tasks and do not represent a chronological experiment.
"""

from collections import defaultdict
from csv import DictReader
from importlib.resources import files
import json
from random import Random
from statistics import mean
from typing import NamedTuple

from curious import drive, learning


SEEDS = 50
COST = 0.04
POLICIES = ("passive", "drive", "adaptive")
BLOCK = 7


class Task(NamedTuple):
    key: str
    topic: str
    context: dict


class Episode(NamedTuple):
    warmup: list
    candidate: Task
    feedback: list
    test: list


def load():
    source = files("curious").joinpath("data").joinpath("swebench.csv")
    with source.open(encoding="utf8", newline="") as stream:
        rows = list(DictReader(stream))
    if (len(rows) != 500 or len({r["task"] for r in rows}) != 500
            or any(r[k] not in {"0", "1"} for r in rows for k in ("before", "after"))):
        raise ValueError("Expected 500 distinct SWE-bench tasks with binary A/B results")
    aliases = {g: f"repo_{i}" for i, g in enumerate(sorted({r["group"] for r in rows}))}
    groups = defaultdict(list)
    answers = {}
    for i, row in enumerate(rows):
        task = Task(f"task_{i}", aliases[row["group"]], {"A": row["before"] == "1"})
        groups[task.topic].append(task)
        answers[task.key] = row["after"] == "1"
    return {k: v for k, v in groups.items() if len(v) >= 2 * BLOCK}, answers


def schedule(groups, seed):
    """Deal without replacement before any policy runs or receives B labels."""
    rng = Random(seed)
    decks = [rng.sample(tasks, len(tasks)) for tasks in groups.values()]
    rounds = []
    for offset in range(0, max(map(len, decks)), BLOCK):
        episodes = []
        for deck in decks:
            batch = deck[offset:offset + BLOCK]
            if len(batch) == BLOCK:
                episodes.append(Episode(batch[:2], batch[2], batch[3:5], batch[5:]))
        if len(episodes) < 2:
            break
        rng.shuffle(episodes)  # Same tie order for both active policies.
        rounds.append(episodes)
    return rounds


def run(rounds, answers, policy):
    if policy not in POLICIES:
        raise ValueError(policy)

    def reveal(task):
        return dict(topic=task.topic, context=task.context, outcome=answers[task.key])

    lessons, actions, forecasts = [], [], {}
    for t, episodes in enumerate(rounds, 1):
        history = [reveal(task) for ep in episodes for task in ep.warmup]
        selected = None
        if policy != "passive":
            offers = [dict(topic=ep.candidate.topic, context=ep.candidate.context, cost=COST)
                      for ep in episodes]
            options = {}
            if policy == "adaptive":
                options["experience"] = dict(round=t, lessons=lessons[-64:])
            choice = drive.decide(history, offers, budget=COST, **options)
            if choice["action"] == "check":
                selected = episodes[choice["index"]]
        actions.append(selected.candidate.key if selected else None)
        if selected:
            checked = history + [reveal(selected.candidate)]
            if policy == "adaptive":
                samples = learning.forecast_pair(history, checked[-1], {x.key: x.context for x in selected.feedback})
                for sample in samples:
                    sample["outcome"] = answers[sample["id"]]
                lessons.append(dict(round=t, topic=selected.candidate.topic,
                                    check_id=selected.candidate.key, samples=samples))
            history = checked
        for ep in episodes:
            for task in ep.test:
                forecasts[task.key] = drive.predict(history, task.topic, task.context)

    # Score every repository in every round, including skipped ones. Test labels
    # are read only after all decisions and forecasts for this split are frozen.
    brier = mean((p - answers[key]) ** 2 for key, p in forecasts.items())
    return dict(brier=brier, queries=sum(x is not None for x in actions), actions=actions)


def evaluate(seeds=SEEDS):
    if type(seeds) is not int or seeds < 1:
        raise ValueError("Expected a positive number of splits")
    groups, answers = load()
    results = []
    for seed in range(seeds):
        rounds = schedule(groups, seed)
        results.append({p: run(rounds, answers, p) for p in POLICIES})

    def compare(policy, baseline):
        gains = [r[baseline]["brier"] - r[policy]["brier"] for r in results]
        return dict(wins=sum(x > 0 for x in gains), ties=gains.count(0),
                    losses=sum(x < 0 for x in gains))

    episodes = sum(map(len, rounds))
    return dict(
        source="SWE-bench Verified, predict B from repository and A",
        note="Repeated splits of the same tasks. A win means lower Brier across all test tasks on a split.",
        seeds=seeds, first_seed=0, last_seed=seeds - 1, unit_cost=COST, query_limit_per_round=1,
        tasks=len(answers), eligible_repositories=len(groups), eligible_tasks=sum(map(len, groups.values())),
        per_repository_per_round=dict(warmup=2, candidates=1, reserved_feedback=2, test=2),
        per_split=dict(rounds=len(rounds), topics_by_round=list(map(len, rounds)),
                       assigned_tasks=BLOCK * episodes, warmup=2 * episodes, candidates=episodes,
                       reserved_feedback=2 * episodes, test=2 * episodes),
        means={p: {k: mean(r[p][k] for r in results) for k in ("brier", "queries")} for p in POLICIES},
        mean_changed_decisions=mean(sum(a != b for a, b in zip(r["drive"]["actions"], r["adaptive"]["actions"]))
                                    for r in results),
        versus_passive={p: compare(p, "passive") for p in ("drive", "adaptive")},
        adaptive_versus_drive=compare("adaptive", "drive"),
    )


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
