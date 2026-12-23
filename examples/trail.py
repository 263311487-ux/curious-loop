"""Run two authorized checks against Python's in-memory CSV writer."""

from curious.trail import trail
from examples.gap import observe


def run():
    rows = [observe(i, dict(comma=bool(i % 2), quote=bool(i % 2))) for i in range(16)]
    turns = [dict(records=rows)]
    update = trail(turns)
    yield update
    turns.append(dict(records=[rows[-1]]))
    yield trail(turns)
    for i, expected in enumerate(("ask", "follow"), start=16):
        if update["action"] != expected or update["target"] != "quoted":
            return
        settings = update["conditions"]
        if settings.keys() != {"comma", "quote"}:
            raise ValueError("Unexpected CSV settings")
        turns.append(dict(records=[observe(i, settings)]))
        update = trail(turns)
        yield update


if __name__ == "__main__":
    import json

    for step in run():
        print(json.dumps(step, indent=2), flush=True)
