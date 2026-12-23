"""Build a portable replay of three simulated project histories."""

import argparse
import json
from pathlib import Path

from curious.lab_export import bundle
from curious.resume import resume, simulated

ROOT = Path(__file__).resolve().parents[1]


def replay():
    paths = {}
    for name in ("reverse", "stable", "dismiss"):
        turns = simulated(name)
        frames = []
        for n in range(len(turns) - 4, len(turns) + 1):
            frame = resume(turns[:n])
            if "events" in turns[n - 1]:
                rows = turns[n - 1]["events"]
                frame["same_hits"] = sum(
                    a["facts"]["backlog"] == b["facts"]["on_time"]
                    for a, b in zip(rows[::2], rows[1::2])
                )
            frames.append(frame)
        paths[name] = frames
    return paths


def build():
    template = (ROOT / "resume.html").read_text(encoding="utf8")
    source = (ROOT / "resume.js").read_text(encoding="utf8")
    if source.count("{{REPLAY}}") != 1:
        raise ValueError("Expected a single replay slot")
    data = json.dumps(replay(), separators=(",", ":"))
    return bundle(template, {"resume.js": source.replace("{{REPLAY}}", data)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    target = parser.parse_args().output
    if target.suffix.lower() != ".html":
        parser.error("Use a new .html file")
    page = build()
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(page)
