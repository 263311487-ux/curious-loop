"""Compare reopening with permanent retirement on paired synthetic event streams."""

import argparse
import json
from random import Random

from curious.resume import _Session, resume

FIELDS = tuple(f"x{i}" for i in range(6))
EVENTS = 704
RATES = (0.05, 0.15)
# Reverse the planted relation in (start, stop], with one-based event positions.
WINDOWS = {
    "stable": (0, 0),
    "one_batch": (256, 320),
    "two_batch": (256, 384),
    "sustained": (256, EVENTS),
    "offset": (288, EVENTS),
    "delayed": (512, EVENTS),
    "dismiss": (256, EVENTS),
}


def sample(seed, scenario, noise):
    """Use identical draws for each scenario, changing only the sign or dismissal."""
    start, stop = WINDOWS[scenario]
    rng = Random(seed)
    a, b, c, d = rng.sample(FIELDS, 4)
    same = rng.choice((False, True))
    events = []
    for i in range(0, EVENTS, 2):
        now, later = ({key: rng.random() < 0.5 for key in FIELDS} for _ in range(2))
        later[d] = now[c]  # A perfect but familiar distractor from the first pair.
        flip = rng.random() < noise
        if i >= 64:
            later[b] = (now[a] == same) ^ flip ^ (start <= i < stop)
        events.extend((dict(id=f"e{i + 1}", facts=now), dict(id=f"e{i + 2}", facts=later)))
    turns = [dict(events=events[:192]), dict(events=events[192:])]
    if scenario == "dismiss":
        turns.insert(1, dict(dismiss=b))
    return turns, (a, b, "same" if same else "opposite")


class _Retire(_Session):
    """Keep the same selection thresholds and review code. Never retry an ordered pair."""

    def _allow(self, row, xs, ys):
        if (row["source"], row["target"]) in self.asked:
            return False
        return super()._allow(row, xs, ys)


def replay(turns, retire=False):
    """Only generated, valid turns with distinct IDs enter the counterfactual session."""
    if retire:
        session = _Retire()
        return [u for turn in turns for u in session.apply(turn)]
    return [u for i in range(1, len(turns) + 1) for u in resume(turns[:i])["updates"]]


def _edge(row):
    return row["source"], row["target"], row["direction"]


def score(updates, edge, scenario):
    """Score each criterion at most once per stream, including streams that stay silent."""
    start, stop = WINDOWS[scenario]
    persistent = stop == EVENTS and scenario != "dismiss"
    a, b, sign = edge
    reverse = (a, b, "opposite" if sign == "same" else "same")
    asks = [u for u in updates if u["action"] == "ask"]
    supported = {(u["asked_at"], _edge(u)) for u in updates
                 if u["action"] == "review" and u["verdict"] == "supported"
                 and u["at"] == u["asked_at"] + 64}

    def confirmed(questions):
        return any((u["at"], _edge(u)) in supported for u in questions)

    initial = [u for u in asks if u["at"] == 192 and _edge(u) == edge]
    changed = [u for u in asks if persistent and u["at"] > start and _edge(u) == reverse]
    reopened = [u for u in changed if u["reopened"] and u["previous_at"] <= start
                and u["previous_direction"] == sign]
    false = [u for u in asks if u["reopened"] and u not in reopened]
    leaked = any(scenario == "dismiss" and u["at"] > 192 and u["action"] in ("ask", "review")
                 and b in _edge(u)[:2] for u in updates)
    return dict(initial_ask=bool(initial), initial_supported=confirmed(initial),
                correct_reopen=bool(reopened), reopen_supported=confirmed(reopened),
                both_supported=confirmed(initial) and confirmed(reopened),
                false_reopen=bool(false), false_supported=confirmed(false),
                reverse_supported=confirmed(changed), interrupted=leaked)


def evaluate(seeds=200, start_seed=0):
    if seeds < 1 or start_seed < 0:
        raise ValueError("Use at least one seed and a nonnegative starting seed")
    scores = {}
    for noise in RATES:
        rows = scores[str(noise)] = {}
        for scenario in WINDOWS:
            counts = rows[scenario] = {}
            for seed in range(start_seed, start_seed + seeds):
                turns, edge = sample(seed, scenario, noise)
                row = score(replay(turns), edge, scenario)
                if WINDOWS[scenario][1] == EVENTS and scenario != "dismiss":
                    baseline = score(replay(turns, retire=True), edge, scenario)
                    row["retire_reverse_supported"] = baseline["reverse_supported"]
                for key, value in row.items():
                    counts[key] = counts.get(key, 0) + int(value)
    return dict(start_seed=start_seed, streams_per_cell=seeds, events=EVENTS, flags=len(FIELDS),
                reversed_after_through={k: list(v) for k, v in WINDOWS.items()}, scenarios=scores,
                design="Independent pairs. A familiar perfect relation, two noise flags and one "
                       "new directed relation after event 64 with 5% or 15% flips. All cells share "
                       "draws by seed. Reversal windows exclude the start and include the end. "
                       "Dismiss withdraws the target immediately after 192, even if never asked.",
                scoring="All counts are streams per cell, including silence. Initial requires "
                        "the exact signed edge at 192. Correct reopen requires that pair asked "
                        "in the original direction before a persistent reversal and in the new "
                        "direction after it. Other reopens, including temporary changes, are false. "
                        "Support requires the matching verdict 64 events after the ask. "
                        "Both requires initial and reopened support. Reverse support also counts "
                        "late first discoveries. Retire forbids reusing an ordered pair under "
                        "otherwise identical thresholds. Interrupted counts any later ask or "
                        "review involving the dismissed flag.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=200)
    parser.add_argument("--start-seed", type=int, default=0)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.seeds, args.start_seed), indent=2))


if __name__ == "__main__":
    main()
