"""Build the same standalone notebook for GitHub Pages and offline use."""

import argparse
from pathlib import Path

from curious.lab_export import bundle


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ("curious/lab/lab-inquiry.js", "curious/lab/note-leads.js", "sample-checks.js", "home.js")


def build():
    sources = {name: (ROOT / name).read_text(encoding="utf-8-sig") for name in SCRIPTS}
    return bundle((ROOT / "index.html").read_text(encoding="utf-8"), sources)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    target = parser.parse_args().output
    if target.suffix.lower() != ".html":
        parser.error("Choose a new .html file")
    html = build()
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(html)
