"""Replay seven batches of real cache hits. Keep all history in the caller."""

from functools import lru_cache
import json
from random import Random

from curious.resume import resume


def observe():
    """Start each pair cold. Change the second lookup from random to A to B."""
    lookup = lru_cache(maxsize=1)(str.upper)
    rng = Random(29)
    for batch in range(7):
        rows = []
        for pair in range(32):
            lookup.cache_clear()
            first = rng.choice("ab")
            second = rng.choice("ab") if batch == 0 else "a" if batch < 4 else "b"
            for key in (first, second):
                before = lookup.cache_info().hits
                lookup(key)
                hit = lookup.cache_info().hits > before
                rows.append(dict(id=f"call_{batch * 64 + len(rows) + 1}",
                                 facts=dict(key_a=key == "a", cache_hit=hit)))
        yield dict(events=rows)


def run(dismiss=False):
    history = []
    for turn in observe():
        history.append(turn)
        result = resume(history)
        yield result
        if dismiss and result["seen"] == 192:
            history.append(dict(dismiss="cache_hit"))
            yield resume(history)


if __name__ == "__main__":
    for muted in (False, True):
        for state in run(muted):
            print(json.dumps(dict(dismiss=muted, seen=state["seen"],
                                  status=state["status"], updates=state["updates"])), flush=True)
