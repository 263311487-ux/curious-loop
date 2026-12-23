"""Two cache workloads with the same last 192 calls, measured in memory."""

from functools import lru_cache
import json
from random import Random

from curious.goals import Goals


def observe(familiar):
    """Clear a one-entry cache per pair. Only the first 32 second keys can differ."""
    rng = Random(28)
    lookup = lru_cache(maxsize=1)(str.upper)
    for i in range(128):
        lookup.cache_clear()
        first = rng.choice(("a", "b"))
        other = rng.choice(("a", "b"))
        second = "a" if familiar or i >= 32 else other
        for j, key in enumerate((first, second)):
            before = lookup.cache_info().hits
            lookup(key)
            hit = lookup.cache_info().hits > before
            yield dict(id=f"call_{2 * i + j + 1}", facts=dict(key_a=key == "a", cache_hit=hit))


def run(familiar):
    session = Goals(progress=True)
    for event in observe(familiar):
        updates = session.feed(event)
        if session.seen in (192, 256):
            yield dict(familiar=familiar, at=session.seen, status=session.status, updates=updates)


if __name__ == "__main__":
    for known in (True, False):
        for step in run(known):
            print(json.dumps(step), flush=True)
