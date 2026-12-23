"""Build a self-contained bilingual replay of every two-check branch."""

import argparse
from itertools import product
import json
from pathlib import Path

from curious.discover import discover, predict, simulated
from curious.lab_export import bundle

ROOT = Path(__file__).resolve().parents[1]


def frame(budget, sequence):
    records = simulated()
    answers = []
    for bit in sequence:
        step = discover(records, budget=budget, answers=answers)
        if step["action"] != "ask":
            raise ValueError("The branch has already stopped")
        answers.append(dict(id=step["id"], target=step["target"], value=bit == "1"))
    result = discover(records, budget=budget, answers=answers)
    by_id = {r["id"]: r for r in records}
    for a in answers:
        by_id[a["id"]]["results"][a["target"]] = a["value"]
    cache = dict(cache=True, batch=False)
    batch = dict(cache=False, batch=True)
    profile = discover(records)["profile"]
    noise = next(r for r in profile if r["target"] == "retry")
    return dict(result, cache=predict(records, "fast", cache), batch=predict(records, "fast", batch),
                retry=predict(records, "retry", cache), noise_gain=noise["gain"])


def replay():
    return {f"{budget}:{seq}": frame(budget, seq)
            for budget in range(3) for n in range(budget + 1)
            for seq in map("".join, product("01", repeat=n))}


def build():
    template = (ROOT / "discover.html").read_text(encoding="utf8")
    source = (ROOT / "discover.js").read_text(encoding="utf8")
    if source.count("{{REPLAY}}") != 1:
        raise ValueError("Expected a single replay slot")
    data = json.dumps(replay(), separators=(",", ":"))
    return bundle(template, {"discover.js": source.replace("{{REPLAY}}", data)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    target = parser.parse_args().output
    if target.suffix.lower() != ".html":
        parser.error("Use a new .html file")
    page = build()
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(page)
