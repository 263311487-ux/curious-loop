"""Embed each prefix of the five local comparison paths into one offline page."""

import argparse
import json
from pathlib import Path

from curious import calibration
from curious.lab_export import bundle
from curious.trail import demo

ROOT = Path(__file__).resolve().parents[1]


def build():
    template = (ROOT / "trail.html").read_text(encoding="utf8")
    source = (ROOT / "trail.js").read_text(encoding="utf8")
    for slot, data in (("{{REPLAY}}", demo()), ("{{FEEDBACK}}", calibration.demo())):
        if source.count(slot) != 1:
            raise ValueError(f"Expected one {slot} slot")
        source = source.replace(slot, json.dumps(data))
    return bundle(template, {"trail.js": source})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    target = parser.parse_args().output
    if target.suffix.lower() != ".html":
        parser.error("Use a new .html file")
    page = build()
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(page)
