"""Replay the Python policy at 30 thresholds for two histories of simulated jobs."""

import argparse
import json
from pathlib import Path

from curious.goals import Goals
from curious.lab_export import bundle
from curious.progress import simulated

ROOT = Path(__file__).resolve().parents[1]
DISPLAY = {("cache_warm", "fast"), ("backlog", "on_time"), ("remote", "retry")}


def _path(events, cost):
    session = Goals(progress=True, cost=cost)
    updates, frames = [], []
    for event in events:
        updates.extend(session.feed(event))
        if session.seen in (192, 256, 320):
            profile = [r for r in session.profile if (r["source"], r["target"]) in DISPLAY]
            if any((r["source"], r["target"]) not in DISPLAY for r in updates):
                raise ValueError("The chart needs another row for this question")
            frames.append(dict(seen=session.seen, status=session.status, updates=updates.copy(), profile=profile))
    return frames


def replay():
    paths = {}
    for name in ("shift", "familiar"):
        events = simulated(name)
        paths[name] = [_path(events, cents / 100) for cents in range(1, 31)]
    return paths


def build():
    template = (ROOT / "progress.html").read_text(encoding="utf8")
    source = (ROOT / "progress.js").read_text(encoding="utf8")
    if source.count("{{REPLAY}}") != 1:
        raise ValueError("Expected a single replay slot")
    data = json.dumps(replay(), separators=(",", ":"))
    return bundle(template, {"progress.js": source.replace("{{REPLAY}}", data)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    target = parser.parse_args().output
    if target.suffix.lower() != ".html":
        parser.error("Use a new .html file")
    page = build()
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(page)
