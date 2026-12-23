"""Embed each prefix of the five local comparison paths into one offline page."""

import argparse
import json
from pathlib import Path

from curious.lab_export import bundle
from curious.trail import demo

ROOT = Path(__file__).resolve().parents[1]


def build():
    template = (ROOT / "trail.html").read_text(encoding="utf8")
    source = (ROOT / "trail.js").read_text(encoding="utf8")
    if source.count("{{REPLAY}}") != 1:
        raise ValueError("Expected one replay slot")
    return bundle(template, {"trail.js": source.replace("{{REPLAY}}", json.dumps(demo()))})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    target = parser.parse_args().output
    if target.suffix.lower() != ".html":
        parser.error("Use a new .html file")
    page = build()
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(page)
