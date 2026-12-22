"""Create a standalone copy of the local README and package.json comparison."""

import argparse
from pathlib import Path

from curious.lab_export import bundle


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ("script-probe.js", "scripts.js")


def build():
    scripts = {name: (ROOT / name).read_text(encoding="utf8") for name in SCRIPTS}
    return bundle((ROOT / "scripts.html").read_text(encoding="utf8"), scripts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    target = parser.parse_args().output
    if target.suffix.lower() != ".html":
        parser.error("Choose a new .html file")
    html = build()
    with target.open("x", encoding="utf8", newline="\n") as stream:
        stream.write(html)
