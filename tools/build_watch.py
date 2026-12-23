"""Build a self-contained timeline using the actual Python event updates."""

import argparse
import json
from pathlib import Path

from curious.lab_export import bundle
from curious.watch import simulated, watch

ROOT = Path(__file__).resolve().parents[1]


def replay():
    result = {}
    for name in ("stable", "burst", "shift"):
        events = simulated(name)
        matches = [e["facts"]["cache_hit"] == e["facts"]["fast"] for e in events]
        result[name] = dict(matches=matches, updates=watch(events)["updates"])
    return result


def build():
    template = (ROOT / "watch.html").read_text(encoding="utf8")
    source = (ROOT / "watch.js").read_text(encoding="utf8")
    if source.count("{{REPLAY}}") != 1:
        raise ValueError("Expected one replay slot")
    return bundle(template, {"watch.js": source.replace("{{REPLAY}}", json.dumps(replay()))})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    target = parser.parse_args().output
    if target.suffix.lower() != ".html":
        parser.error("Use a new .html file")
    page = build()
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(page)
