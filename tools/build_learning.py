"""Precompute all four counterfactuals with the actual Python selector."""

import argparse
from itertools import product
import json
from pathlib import Path

from curious.lab_export import bundle
from curious.learning import demo

ROOT = Path(__file__).resolve().parents[1]


def replay():
    cases = {}
    for a, b in product((False, True), repeat=2):
        result = demo(a, b)
        key = f"{int(a)}{int(b)}"
        cases[key] = dict(a=result["gains"][0], b=result["gains"][1], choice=result["next_topic"])
    forecasts = result["lessons"][0]["samples"][0]
    return dict(before=forecasts["before"], after=forecasts["after"], cases=cases)


def build():
    template = (ROOT / "learning.html").read_text(encoding="utf8")
    source = (ROOT / "learning.js").read_text(encoding="utf8")
    if source.count("{{REPLAY}}") != 1:
        raise ValueError("Expected one replay slot")
    return bundle(template, {"learning.js": source.replace("{{REPLAY}}", json.dumps(replay()))})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    target = parser.parse_args().output
    if target.suffix.lower() != ".html":
        parser.error("Use a new .html file")
    page = build()
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(page)
