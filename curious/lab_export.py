"""Bundle interactive tools without a web server or external scripts."""

from base64 import b64encode
from hashlib import sha256
from html import escape
from importlib.resources import files
from pathlib import Path
import re


_SCRIPTS = {"lab": ("lab-core.js", "lab-inquiry.js", "lab.js"),
            "paired": ("paired-core.js", "paired.js"),
            "seek": ("../lab/lab-core.js", "seek-core.js", "seek.js"),
            "bridge": ("../lab/lab-core.js", "bridge-core.js", "bridge.js"),
            "connect": ("connect-core.js", "connect.js")}
_POLICY = "script-src 'self'"


def render(tool="lab") -> str:
    """Pin each inline script to the bytes the HTML parser sees after LF normalization."""
    if tool not in _SCRIPTS:
        raise ValueError("Unknown tool")
    folder = files("curious").joinpath(tool)
    template = folder.joinpath(tool + ".html").read_text(encoding="utf-8-sig")
    if tool == "paired":
        sample = files("curious").joinpath("data").joinpath("swebench.csv").read_text(encoding="utf-8")
        if template.count("{{SAMPLE_CSV}}") != 1:
            raise ValueError("Expected one slot for the public comparison")
        template = template.replace("{{SAMPLE_CSV}}", escape(sample))
    scripts = {}
    for name in _SCRIPTS[tool]:
        asset = (files("curious").joinpath("lab").joinpath("lab-core.js")
                 if name == "../lab/lab-core.js" else folder.joinpath(name))
        scripts[name] = asset.read_text(encoding="utf-8-sig")
    return bundle(template, scripts)


def bundle(template: str, scripts: dict[str, str]) -> str:
    """Embed the explicit, ordered scripts from a trusted page template."""
    tags = [f'<script src="{name}"></script>' for name in scripts]
    if (template.count(_POLICY) != 1 or template.count("\n".join(tags)) != 1
            or len(re.findall(r"<script\b", template, re.I)) != len(tags)):
        raise ValueError("Unexpected page template. Check the script tags and content policy.")

    hashes = []
    inline = []
    for name, source in scripts.items():
        if not source.strip() or re.search(r"</?script\b|<!--|\x00", source, re.I):
            raise ValueError(f"Cannot inline {name}. Check for empty content or HTML delimiters.")
        digest = b64encode(sha256(source.encode("utf-8")).digest()).decode("ascii")
        hashes.append(f"'sha256-{digest}'")
        inline.append(f"<script>{source}</script>")
    template = template.replace(_POLICY, "script-src " + " ".join(hashes))
    return template.replace("\n".join(tags), "\n".join(inline))


def export(path: Path, tool="lab") -> None:
    if path.suffix.lower() != ".html":
        raise ValueError("Choose a new .html filename")
    page = render(tool)
    with path.open("x", encoding="utf-8", newline="\n") as output:
        output.write(page)
