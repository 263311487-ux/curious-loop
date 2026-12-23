"""Embed the three ordered prefixes of each simulated episode in one HTML file."""

import argparse
import json
from pathlib import Path

from curious.goals import BATCH, goals, simulated
from curious.lab_export import bundle

ROOT = Path(__file__).resolve().parents[1]


def replay():
    paths = {}
    for scenario in ("switch", "stable", "noise"):
        events = simulated(scenario)
        paths[scenario] = [goals(events[:n]) for n in range(BATCH, len(events) + 1, BATCH)]
    return paths


def build():
    template = (ROOT / "goals.html").read_text(encoding="utf8")
    source = (ROOT / "goals.js").read_text(encoding="utf8")
    if source.count("{{REPLAY}}") != 1:
        raise ValueError("Expected a single replay slot")
    return bundle(template, {"goals.js": source.replace("{{REPLAY}}", json.dumps(replay()))})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    target = parser.parse_args().output
    if target.suffix.lower() != ".html":
        parser.error("Use a new .html file")
    page = build()
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(page)
