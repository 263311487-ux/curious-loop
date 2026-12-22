"""Build the bilingual, offline project assistant demonstration."""

import argparse
from html import escape
from pathlib import Path

from curious.enable import block
from curious.lab_export import bundle


ROOT = Path(__file__).resolve().parents[1]


def build():
    template = (ROOT / "wonder.html").read_text(encoding="utf8")
    if template.count("{{ROUTINE}}") != 1:
        raise ValueError("Expected one project instructions slot")
    return bundle(template.replace("{{ROUTINE}}", escape(block())),
                  {"wonder.js": (ROOT / "wonder.js").read_text(encoding="utf8")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    target = parser.parse_args().output
    if target.suffix.lower() != ".html":
        parser.error("Choose a new .html file")
    html = build()
    with target.open("x", encoding="utf8", newline="\n") as stream:
        stream.write(html)
