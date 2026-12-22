"""Turn explicit inputs into traceable leads. All text here is untrusted data."""

from datetime import datetime, timedelta, timezone
import hashlib
import json
import re
import sys
from pathlib import Path

from . import experiment, docs_probe

MAX_INPUT = 1_048_576
OPEN = re.compile(
    r"^\s*(?:[-*]\s+)?\[ \]\s+|(?:\b(?:TODO|FIXME|untested|unverified|open question|"
    r"we wonder|what if|not yet tested)\b|待验证|尚未实测|未复测|待核实|还没验证|未解决|假如|如果.+会怎样)",
    re.I,
)
CLOSED = re.compile(r"^\s*(?:[-*]\s+)?\[x\]", re.I)
FENCE = re.compile(r"^\s*(\x60{3,}|~{3,})")


def read(path: Path) -> str:
    if not path.is_file() or path.is_symlink():
        raise ValueError(f"Choose a regular file: {path.name}")
    with path.open("rb") as stream:
        data = stream.read(MAX_INPUT + 1)
    if len(data) > MAX_INPUT:
        raise ValueError(f"{path.name} exceeds 1 MiB")
    return data.decode("utf-8-sig")


def leads(text, source):
    fence = None
    for line, raw in enumerate(text.splitlines(), start=1):
        match = FENCE.match(raw)
        if match:
            mark = match[1]
            if not fence:
                fence = mark
            elif mark.startswith(fence):
                fence = None
            continue
        if fence or CLOSED.search(raw) or not OPEN.search(raw):
            continue
        quote = re.sub(r"^\s*(?:[-*]\s+)?(?:\[ \]\s+)?", "", raw).strip()
        if not quote:
            continue
        quote = quote[:400]
        question = quote if quote.endswith(("?", "？")) else f"What observation would settle “{quote}”?"
        yield open_lead(question, f"{source}:{line}", quote)


def open_lead(question, source, quote):
    return {
        "kind": "question", "source": source, "status": "open",
        "observation": quote, "question": question,
        "prediction": "No prediction recorded yet.",
        "evidence": "No test has run for this lead.",
        "steps": [],
        "next": "State what would change your mind. Compare one changed input with a control.",
    }


def identify(finding):
    # Line numbers can move without changing the question. Evidence changes matter.
    stable = {**finding, "source": re.sub(r":\d+$", "", finding["source"])}
    if finding["kind"] == "missing-script":
        stable = {key: stable.get(key) for key in ("kind", "source", "question", "manifest", "next")}
        if "folder" in finding:
            stable["folder"] = finding["folder"]
        if "parent" in finding:
            stable["parent"] = finding["parent"]
    if finding["kind"] == "connection":
        stable["steps"] = [step["detail"] for step in finding["steps"]]
    payload = json.dumps(stable, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()[:20]


def explore(notes=None, manifest=None, csv=None):
    if manifest and not notes:
        raise ValueError("--manifest requires --notes for comparison")
    items = []
    if csv:
        items.extend(experiment.discover(read(csv), csv.name))
    if notes:
        text = read(notes)
        if manifest:
            for item in docs_probe.discover(text, notes.name, read(manifest)):
                item["manifest"] = manifest.name
                items.append(item)
        items.extend(leads(text, notes.name))
    return items


class Notebook:
    """One immutable local file per lead or review. Data never becomes executable."""

    def __init__(self, root):
        if root.is_symlink():
            raise ValueError("Choose a non-symlink memory directory")
        root.mkdir(parents=True, exist_ok=True)
        self.root = root
        self._last = datetime.min.replace(tzinfo=timezone.utc)

    def timestamp(self):
        # Coarse system clocks can report identical times for a parent and its child.
        now = datetime.now(timezone.utc)
        self._last = max(now, self._last + timedelta(microseconds=1))
        return self._last.isoformat(timespec="microseconds")

    def path(self, key, suffix="lead"):
        if not re.fullmatch("[a-f0-9]{20}", key):
            raise ValueError("Invalid receipt ID")
        return self.root / f"{key}.{suffix}.json"

    @staticmethod
    def save(path, item):
        payload = json.dumps(item, indent=2, ensure_ascii=False)
        with path.open("x", encoding="utf8") as output:
            output.write(payload + "\n")

    def record(self, key, result, evidence, follow_up, outcome="unclear"):
        parent = self.path(key)
        if not parent.is_file() or parent.is_symlink():
            raise ValueError("Unknown receipt ID")
        fields = [result, evidence]
        if follow_up is not None:
            fields.append(follow_up)
        if any(not s.strip() or len(s) > 2000 for s in fields):
            raise ValueError("Supply 1–2000 characters per review field")
        review = {"parent": key, "result": result, "evidence": evidence,
                  "follow_up": follow_up, "status": "reported", "outcome": outcome,
                  "saved_at": datetime.now(timezone.utc).isoformat()}
        self.save(self.path(key, "review"), review)
        return review

    def load(self):
        """Skip damaged entries without hiding a warning or editing history."""
        leads, reviews = [], []
        for file in sorted(self.root.glob("*.json")):
            match = re.fullmatch(r"([a-f0-9]{20})\.(lead|review)\.json", file.name)
            if not match:
                continue
            key, kind = match.groups()
            try:
                data = json.loads(read(file))
                if not isinstance(data, dict) or not isinstance(data.get("saved_at", ""), str):
                    raise ValueError("Expected an object with an optional timestamp")
                if kind == "lead":
                    if data.get("id") != key or not all(isinstance(data.get(k), str) for k in
                            ("status", "source", "kind", "question", "observation",
                             "prediction", "evidence", "next")):
                        raise ValueError("Invalid lead")
                    if not isinstance(data.get("steps"), list) or not all(
                            isinstance(s, dict) and isinstance(s.get("detail"), str)
                            and isinstance(s.get("label"), str) for s in data["steps"]):
                        raise ValueError("Invalid steps")
                    if "parent" in data and not isinstance(data["parent"], str):
                        raise ValueError("Invalid parent")
                    stable = {k: v for k, v in data.items() if k not in ("id", "saved_at")}
                    if identify(stable) != key:
                        raise ValueError("Receipt ID does not match its contents")
                    if data.get("saved_at"):
                        stamp = datetime.fromisoformat(data["saved_at"])
                        if stamp.tzinfo is None or stamp.year >= 9999:
                            raise ValueError("Invalid timestamp")
                        self._last = max(self._last, stamp.astimezone(timezone.utc))
                    leads.append(data)
                else:
                    if (data.get("parent") != key or not all(isinstance(data.get(k), str)
                            for k in ("result", "evidence")) or
                            not isinstance(data.get("follow_up"), (str, type(None))) or
                            data.get("outcome", "unclear") not in ("useful", "dismissed", "unclear")):
                        raise ValueError("Invalid review")
                    reviews.append(data)
            except (OSError, ValueError, RecursionError, TypeError) as exc:
                print(f"Skipping {file.name}: {exc}", file=sys.stderr)
        return sorted(leads, key=lambda item: item.get("saved_at", "")), reviews

    @staticmethod
    def children(reviews):
        for data in reviews:
            key = data["parent"]
            if data.get("follow_up"):
                lead = open_lead(data["follow_up"], key, data["result"])
                lead["parent"] = key
                lead["prior_evidence"] = data["evidence"]
                yield lead


def select(candidates, budget, notebook=None):
    """Rank measured counterexamples, then follow-ups, then open questions."""
    seen = set()
    selected = []
    for item in candidates:
        key = identify(item)
        if key in seen:
            continue
        seen.add(key)
        receipt = {"id": key, **item}
        if notebook:
            receipt["saved_at"] = notebook.timestamp()
            try:
                notebook.save(notebook.path(key), receipt)
            except FileExistsError:
                continue
        selected.append(receipt)
        if len(selected) == budget:
            break
    return selected
