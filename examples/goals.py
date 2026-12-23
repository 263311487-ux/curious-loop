"""Measure Python LRU cache hits during a small, controlled workload."""

from functools import lru_cache
import json
from random import Random

from curious.goals import Goals


def observe(mode):
    """Start each pair cold. Change only the second lookup policy after 32 pairs."""
    if mode not in ("repeat", "random", "pinned"):
        raise ValueError("Choose repeat, random or pinned")
    rng = Random(27)
    lookup = lru_cache(maxsize=1)(str.upper)
    for i in range(64):
        lookup.cache_clear()
        first = rng.choice(("a", "b"))
        other = rng.choice(("a", "b"))
        second = "a" if i < 32 or mode == "pinned" else first if mode == "repeat" else other
        for j, key in enumerate((first, second)):
            before = lookup.cache_info().hits
            lookup(key)
            hit = lookup.cache_info().hits > before
            yield dict(id=f"call_{2 * i + j + 1}", facts=dict(key_a=key == "a", cache_hit=hit))


def run(mode):
    stream = Goals()
    for event in observe(mode):
        yield from stream.feed(event)


if __name__ == "__main__":
    for name in ("pinned", "random", "repeat"):
        for update in run(name):
            print(json.dumps(dict(workload=name, **update)), flush=True)
