"""Trace one currently missing script along local first-parent history."""

from dataclasses import dataclass
from functools import lru_cache
import os
from pathlib import Path
import re
import subprocess

from .docs_probe import _NAME, inspect_package


_OID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
_FILES = ("README.md", "package.json")
_REASONS = {
    "no-examples": "No supported npm run examples in the starting README.",
    "all-declared": "Every recognized example has a matching script name.",
    "not-missing": "No missing example for that exact name at the starting commit.",
    "history-gap": "A snapshot or earlier history is unavailable. No transition established.",
    "history-end": "The name was already missing at the first commit.",
    "depth-limit": "The comparison budget ran out before the mismatch began.",
    "definition-removed": "The example was present on both sides. The manifest dropped its name.",
    "example-appeared": "Only the child has a recognized example. Both manifests lack the name.",
    "both-changed": "Only the child has a recognized example. Only the parent declares the name.",
}


@dataclass(frozen=True)
class Snapshot:
    commit: str
    readme: str
    examples: dict[str, int]
    names: list[str]
    version: str | None

    def evidence(self, script):
        return dict(commit=self.commit, line=self.examples.get(script), version=self.version,
                    declared=script in self.names if script else None)


def _transition(report, parent, child):
    name = report["script"]
    was_declared = name in parent.names
    if name in parent.examples:
        reason = "definition-removed"
    else:
        reason = "both-changed" if was_declared else "example-appeared"
    previous = set(parent.names)
    added = [key for key in child.names if key not in previous and re.fullmatch(_NAME, key)]
    follow_up = "Which package and working directory does the guide intend?"
    if was_declared:
        follow_up = ("Do any added scripts cover the same files and rules as the removed one?"
                     if added else "Which check, if any, now covers the removed script's work?")
    report.update(status="traced", reason=reason, parent=parent.evidence(name), child=child.evidence(name),
                  readme_unchanged=parent.readme == child.readme, added_scripts=added[:8],
                  added_count=len(added), next=follow_up)
    return report


def _start(snapshot, script):
    declared = set(snapshot.names)
    missing = [name for name in snapshot.examples if name not in declared]
    if script is None and missing:
        script = missing[0]
    if script in missing:
        reason = None
    elif script:
        reason = "not-missing"
    else:
        reason = "all-declared" if snapshot.examples else "no-examples"
    question = None if reason else f"When did the current mismatch for npm run {script} begin?"
    return dict(status="quiet" if reason else "inconclusive", reason=reason, script=script,
                question=question, steps=0, start=snapshot.evidence(script), parent=None, child=None)


def demo():
    """Replay verified excerpts from the adjacent clean-css commits, without Git."""
    examples = {"bench": 940, "browserify": 941, "check": 942}
    readme = "480933c27d5c96300f350c3e8b1ecc91456aacd6d6a538cc03675b17088e34ec"
    parent = Snapshot("68b1de69d59eab1023a7f3925bc5590efda9cebb", readme, examples,
                      ["browserify", "bench", "check", "prepublish", "test"], "5.2.4")
    child = Snapshot("a248a15c5e7e73713ebcc5858978d8ef7d1990d7", readme, examples,
                     ["browserify", "bench", "lint", "test"], "5.2.4")
    report = _start(child, None)
    report.update(demo="clean-css", steps=1)
    return _transition(report, parent, child)


def _reader(repo):
    """Use literal paths and raw blobs. Never check out code or fetch missing objects."""
    root = repo.resolve()
    if not root.is_dir() or not ((root / ".git").exists() or (root / "HEAD").is_file()):
        raise ValueError("Choose the root of a local Git repository or a bare repository")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0",
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_CEILING_DIRECTORIES=str(root.parent), GIT_GRAFT_FILE=os.devnull)

    def git(*args):
        try:
            return subprocess.run(
                ["git", "--no-pager", "--no-lazy-fetch", "--no-replace-objects", "--no-optional-locks",
                 "--literal-pathspecs", "-C", str(root), *args], env=env, timeout=15, check=True,
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            ).stdout
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError("Cannot read local Git data. Check Git 2.45+, the repository and commit ID.") from exc

    @lru_cache(maxsize=2)
    def blob(oid):
        return git("cat-file", "blob", oid).decode("utf-8")

    @lru_cache(maxsize=2)
    def parse(readme, package):
        return inspect_package(blob(readme), blob(package))

    def snapshot(commit):
        entries = {}
        for row in git("ls-tree", "-l", commit, "--", *_FILES).decode("ascii").splitlines():
            mode, kind, oid, size, name = row.split()
            if (mode not in ("100644", "100755") or kind != "blob" or not _OID.fullmatch(oid)
                    or not size.isdigit() or int(size) > 1_048_576 or name in entries):
                raise ValueError("Unsupported entry")
            entries[name] = oid
        if set(entries) != set(_FILES):
            raise ValueError("Missing files")
        readme, package = (entries[name] for name in _FILES)
        return Snapshot(commit, readme, *parse(readme, package))

    return git, snapshot


def investigate(repo: Path, rev=None, depth=None, script=None):
    rev = "HEAD" if rev is None else rev
    depth = 50 if depth is None else depth
    if rev != "HEAD" and not _OID.fullmatch(rev.lower()):
        raise ValueError("Use HEAD or a full commit ID with --rev")
    if not 1 <= depth <= 200:
        raise ValueError("Use --depth 1 through 200")
    if script is not None and not re.fullmatch(_NAME, script):
        raise ValueError("Choose one literal npm script name")
    git, snapshot = _reader(repo)
    fields = git("rev-parse", "--show-prefix", "--is-bare-repository", "--is-inside-work-tree",
                 "--verify", rev + "^{commit}").decode("ascii").splitlines()
    if fields[:-1] not in (["", "true", "false"], ["", "false", "true"]):
        raise ValueError("Choose the repository root or bare directory")
    start = fields[-1]
    if not _OID.fullmatch(start) or (rev != "HEAD" and rev.lower() != start):
        raise ValueError("Choose a full commit ID")
    try:
        child = snapshot(start)
    except (ValueError, RecursionError) as exc:
        raise ValueError("Need a committed root README.md and valid package.json, "
                         "both regular UTF-8 files up to 1 MiB each") from exc
    report = _start(child, script)
    if report["status"] == "quiet":
        return report
    name = report["script"]
    try:
        while True:
            # Ask for one edge at a time. Older gaps must not hide a nearer transition.
            family = git("rev-list", "--no-walk", "--parents", child.commit).decode("ascii").split()
            if len(family) == 1:
                shallow = git("rev-parse", "--is-shallow-repository").strip() == b"true"
                report["reason"] = "history-gap" if shallow else "history-end"
                break
            if report["steps"] == depth:
                report["reason"] = "depth-limit"
                break
            parent = snapshot(family[1])
            report["steps"] += 1
            if name not in parent.examples or name in parent.names:
                return _transition(report, parent, child)
            child = parent
    except (ValueError, RecursionError):
        report["reason"] = "history-gap"
    return report


def describe(report):
    lines = []
    if report.get("demo"):
        lines.append("DEMO · Replay of two pinned clean-css records")
    if report["question"]:
        lines.append(report["question"])
    lines.append(f"{report['status'].upper()} · {_REASONS[report['reason']]}")
    for key in ("start", "parent", "child"):
        row = report[key]
        if row is None or (key == "start" and row == report["child"]):
            continue
        label = f"  {key.capitalize():6} {row['commit'][:12]}"
        if row["declared"] is not None:
            location = f"README.md:{row['line']}" if row["line"] else "no recognized example"
            label += f"  {location}  {'declared' if row['declared'] else 'absent'}"
        if row["version"]:
            label += f"  version {row['version']}"
        lines.append(label)
    if report["status"] == "traced":
        lines.append("  README bytes " + ("unchanged" if report["readme_unchanged"] else "changed"))
        if report["added_scripts"]:
            shown = report["added_scripts"]
            extra = report["added_count"] - len(shown)
            suffix = f" (+{extra} more)" if extra else ""
            lines.append("  Added names (clues only)  " + ", ".join(shown) + suffix)
        lines.append("Next · " + report["next"])
    lines.append(f"First-parent comparisons: {report['steps']}. No project scripts ran.")
    return "\n".join(lines)
