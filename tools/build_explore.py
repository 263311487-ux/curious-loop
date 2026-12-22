"""Build a standalone, bilingual replay of the real local planner's decisions."""

import argparse
from html import escape
import json
from pathlib import Path

from curious.explore import demo
from curious.lab_export import bundle


ROOT = Path(__file__).resolve().parents[1]


def records():
    # Only the bundled public cases may appear on Pages. No user paths or memory.
    result = {}
    for key, when in (("early", 2), ("later", 3), ("same", None)):
        events = list(demo(when))
        result[key] = events[:3] if key == "same" else events
    return result


def build():
    template = (ROOT / "explore.html").read_text(encoding="utf8")
    if template.count("{{REPLAY}}") != 1:
        raise ValueError("Expected one replay slot")
    data = json.dumps(records(), ensure_ascii=False, separators=(",", ":"))
    return bundle(template.replace("{{REPLAY}}", escape(data)),
                  {"explore.js": (ROOT / "explore.js").read_text(encoding="utf8")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    target = parser.parse_args().output
    if target.suffix.lower() != ".html":
        parser.error("Choose a new .html file")
    html = build()
    with target.open("x", encoding="utf8", newline="\n") as stream:
        stream.write(html)
