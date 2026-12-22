"""Compare literal, local npm run examples with an explicitly paired manifest."""

import json
import re
from difflib import get_close_matches

_SHELLS = {"sh", "shell", "bash", "zsh", "console", "shellsession", "fish", "powershell", "pwsh"}
_FENCE = re.compile(r" {0,3}(\x60{3,}|~{3,})(.*)")
_SPAN = re.compile(r"(?<![\\\x60])(\x60+)(?!\x60)([^\x60]+)\1(?!\x60)")
_NAME = r"[A-Za-z0-9_][A-Za-z0-9_.:-]{0,79}"
_COMMAND = re.compile(rf"(?:\$[ \t]+)?npm[ \t]+run[ \t]+({_NAME})(.*)")
_ARG = re.compile(r"[-+a-zA-Z0-9_=./:@,]+")
_ROUTING = re.compile(
    r"^(?:-w.*|-g|--(?:if[-_]?present|ws|workspaces?|include-workspace-root|prefix|global|location)(?:=.*)?)$",
    re.I,
)
_CHANGE_DIR = re.compile(
    r"(?:^|&&|\|\||;)[ \t]*(?:\$[ \t]+)?"
    r"(?:cd|chdir|pushd|popd|set-location|push-location|pop-location|sl)(?=[ \t;|&]|$)",
    re.I | re.ASCII,
)


def _literal(code: str) -> str | None:
    match = _COMMAND.fullmatch(code.strip())
    if not match:
        return None
    name, rest = match.groups()
    if rest and not rest[0].isspace():
        return None
    forwarded = False
    for token in rest.split():
        if token.startswith("#"):
            break
        # After --, flags belong to the script, not to npm.
        if token == "--":
            forwarded = True
        elif not _ARG.fullmatch(token) or (not forwarded and _ROUTING.fullmatch(token)):
            return None
    return name


def _examples(text: str):
    closing = None
    shell = continuation = False
    comment = False
    for line_no, line in enumerate(text.splitlines(), 1):
        if closing:
            if closing.fullmatch(line):
                closing = None
                continue
            if shell:
                # The rest of this block may target a different package.
                # Never follow paths from the guide to look for its manifest.
                if _CHANGE_DIR.search(line):
                    shell = False
                    continue
                name = _literal(line)
                if name and not continuation:
                    yield name, line_no
                continuation = line.rstrip().endswith(("\\", "|", "&&"))
            continue

        if comment:
            comment = "-->" not in line
            continue
        if "<!--" in line:
            comment = "-->" not in line.split("<!--", 1)[1]
            continue
        opening = _FENCE.fullmatch(line)
        if opening and not (opening[1][0] == "\x60" and "\x60" in opening[2]):
            marker, info = opening.groups()
            closing = re.compile(r" {0,3}" + marker[0] + "{" + str(len(marker)) + r",}[ \t]*")
            shell = bool(info.strip()) and info.split()[0].lower() in _SHELLS
            continuation = False
            continue
        for span in _SPAN.finditer(line):
            name = _literal(span[2])
            if name:
                yield name, line_no


def _reject_constant(value: str):
    raise ValueError("Expected finite JSON values in package.json.")


def _unique_object(pairs: list[tuple]) -> dict:
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate JSON key in package.json.")
    return data


def inspect_package(text: str, manifest: str) -> tuple[dict[str, int], list[str], str | None]:
    """Parse both sources once, keeping only names, line numbers and a short version label."""
    for content in (text, manifest):
        if not isinstance(content, str) or len(content.encode("utf-8")) > 1_048_576:
            raise ValueError("Expected Markdown and package.json text up to 1 MiB each.")
    try:
        package = json.loads(manifest.removeprefix("\ufeff"), object_pairs_hook=_unique_object,
                             parse_constant=_reject_constant)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Invalid package.json.") from exc
    if not isinstance(package, dict):
        raise ValueError("Expected a package.json object.")
    scripts = package.get("scripts", {})
    if not isinstance(scripts, dict) or any(not isinstance(cmd, str) for cmd in scripts.values()):
        raise ValueError("Expected package.json scripts to map names to strings.")

    examples = {}
    for name, line in _examples(text.removeprefix("\ufeff")):
        examples.setdefault(name, line)
    if sum(name not in scripts for name in examples) > 128:
        raise ValueError("More than 128 missing scripts. Try a smaller Markdown excerpt.")
    version = package.get("version")
    if not isinstance(version, str) or not re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z.+_-]{0,79}", version):
        version = None
    return examples, list(scripts), version


def inspect_scripts(text: str, manifest: str) -> tuple[dict[str, int], list[str]]:
    """Return each supported name's first line and declared names in source order."""
    examples, scripts, _ = inspect_package(text, manifest)
    return examples, scripts


def discover(text: str, source: str, manifest: str, *, include_name=False) -> list[dict]:
    """Report one discrepancy per script, citing its first documented example."""
    if not isinstance(source, str) or not source.strip():
        raise ValueError("Expected a Markdown source label.")
    examples, scripts = inspect_scripts(text, manifest)
    declared = set(scripts)
    candidates = [key for key in scripts if re.fullmatch(_NAME, key)]
    findings = []
    for name, line in examples.items():
        if name in declared:
            continue
        location = f"{source}:{line}"
        close = get_close_matches(name, candidates, n=1, cutoff=0.66) if len(candidates) <= 256 else []
        lead = (f"Similar name: npm run {close[0]}. Check whether it serves the same purpose."
                if close else "Check which package and script this example targets.")
        findings.append({
            "kind": "missing-script",
            **({"script": name} if include_name else {}),
            "status": "counterexample",
            "source": location,
            "question": f"Does the paired package.json define {name}?",
            "observation": f"{location} shows npm run {name}.",
            "prediction": f"The scripts object contains the exact key {name}.",
            "evidence": f"No exact match for {name} among {len(scripts)} declared scripts.",
            "next": lead,
            "steps": [
                {"label": "Read example", "detail": f"{location} — npm run {name}"},
                {"label": "Check scripts", "detail": f"{name} is absent from this package.json. No commands ran."},
                {"label": "Look for alternatives", "detail": lead},
            ],
        })
    return findings
