"""Bundle the public experiment lab without a web server or external scripts."""

from base64 import b64encode
from hashlib import sha256
from importlib.resources import files
from pathlib import Path
import re


_SCRIPTS = ("lab-core.js", "lab-inquiry.js", "lab.js")
_POLICY = "script-src 'self'"


def render() -> str:
    """Pin each inline script to the bytes the HTML parser sees after LF normalization."""
    folder = files("curious").joinpath("lab")
    template = folder.joinpath("lab.html").read_text(encoding="utf-8-sig")
    tags = [f'<script src="{name}"></script>' for name in _SCRIPTS]
    if (template.count(_POLICY) != 1 or template.count("\n".join(tags)) != 1
            or len(re.findall(r"<script\b", template, re.I)) != len(tags)):
        raise ValueError("Unexpected lab template. Check the script tags and content policy.")

    hashes = []
    inline = []
    for name in _SCRIPTS:
        source = folder.joinpath(name).read_text(encoding="utf-8-sig")
        if not source.strip() or re.search(r"</?script\b|<!--|\x00", source, re.I):
            raise ValueError(f"Cannot inline {name}. Check for empty content or HTML delimiters.")
        digest = b64encode(sha256(source.encode("utf-8")).digest()).decode("ascii")
        hashes.append(f"'sha256-{digest}'")
        inline.append(f"<script>{source}</script>")
    template = template.replace(_POLICY, "script-src " + " ".join(hashes))
    return template.replace("\n".join(tags), "\n".join(inline))


def export(path: Path) -> None:
    if path.suffix.lower() != ".html":
        raise ValueError("Choose a new .html filename")
    page = render()
    with path.open("x", encoding="utf-8", newline="\n") as output:
        output.write(page)
