"""One pending prediction per opted-in project. Store immutable events outside it."""

import hashlib
import json
import os
from pathlib import Path
import re
import sys
from uuid import uuid4

from . import scope
from .inquiry import _text, _unique


def location(project):
    scope._directory(project)
    root = project.resolve(strict=True)
    info = root.stat()
    identity = [os.path.normcase(str(root)), info.st_dev, info.st_ino]
    key = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
    home = Path.home()
    scope._directory(home)
    parent = home / ".curious-loop"
    store = parent / key
    if (parent.is_relative_to(root) or root.is_relative_to(parent)
            or parent.resolve().is_relative_to(root) or root.is_relative_to(parent.resolve())):
        raise ValueError("Choose a project separate from the home notebook directory")
    for directory in (parent, store):
        if os.path.lexists(directory):
            scope._directory(directory)
            if os.name == "posix":
                stat = directory.stat()
                if stat.st_uid != os.getuid() or stat.st_mode & 0o077:
                    raise ValueError("Use a private notebook directory owned by your account (0700)")
    return store


def register(project, host):
    store = location(project)
    for directory in (store.parent, store, store / host):
        directory.mkdir(mode=0o700, exist_ok=True)
        scope._directory(directory)
    return store


def _active(project):
    from .enable import _read, _target, installed
    store = location(project)
    for host in ("codex", "claude"):
        marker = store / host
        if not os.path.lexists(marker):
            continue
        scope._directory(marker)
        if host == "codex" and os.path.lexists(project / "AGENTS.override.md"):
            continue
        path = _target(project, host)
        if os.path.lexists(path):
            raw, _ = _read(path)
            if installed(raw.decode("utf-8-sig").replace("\r\n", "\n")) == "remember":
                return store
    raise ValueError("No active notebook here. Run from a locally enabled project root.")


def _idea(item):
    fields = {"question", "prediction", "falsifier"}
    if not isinstance(item, dict) or set(item) != fields:
        raise ValueError("Supply exactly question, prediction and falsifier as JSON")
    return {k: _text(item[k], k, 240) for k in sorted(fields)}


def _latest(store):
    # Sequential names also provide compare-and-set. Two writers observing the
    # same head must create the same next file and only one can succeed.
    size = last = 0
    for path in store.iterdir():
        if path.name in ("codex", "claude") or re.fullmatch(r"\.[a-f0-9]{32}\.pending", path.name):
            continue
        if (not re.fullmatch(r"[0-9]{6}\.json", path.name) or path.stem == "000000"
                or not scope._plain(path.lstat())):
            raise ValueError("Unexpected notebook entry. Inspect the directory manually.")
        size += 1
        last = max(last, int(path.stem))
    if size != last:
        raise ValueError("Incomplete notebook sequence. Check your private backup.")
    if not size:
        return 0, None
    path = store / f"{size:06}.json"
    if path.stat().st_size > 8192:
        raise ValueError("Invalid notebook entry")
    with open(path, "rb", opener=scope._open) as stream:
        if not scope._plain(os.fstat(stream.fileno())):
            raise ValueError("Expected a plain notebook entry")
        row = json.loads(stream.read(8193).decode("utf8"), object_pairs_hook=_unique)
    if (not isinstance(row, dict) or not isinstance(row.get("id"), str)
            or not re.fullmatch("[0-9a-f]{32}", row["id"])):
        raise ValueError("Invalid notebook ID")
    key = row.pop("id")
    if size % 2:
        return size, {"id": key, **_idea(row)}
    if set(row) != {"closed"} or row["closed"] is not True:
        raise ValueError("Invalid notebook close record")
    return size, None


def run(args):
    project = Path.cwd()
    if args.action == "path":
        return str(location(project))
    store = _active(project)
    if args.action == "keep":
        raw = getattr(sys.stdin, "buffer", sys.stdin).read(8193)
        if isinstance(raw, str):
            raw = raw.encode("utf8")
        if len(raw) > 8192:
            raise ValueError("Limit the JSON input to 8192 UTF-8 bytes")
        idea = _idea(json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique))
    size, pending = _latest(store)
    if args.action == "show":
        return json.dumps(pending, ensure_ascii=getattr(sys.stdout, "encoding", None) != "utf-8")
    if size >= 999999:
        raise ValueError("Notebook full. Back it up and archive it before continuing.")
    if args.action == "keep":
        if pending:
            raise ValueError("A question is still open. Leave it in place until settled.")
        row = {"id": uuid4().hex, **idea}
    else:
        if not pending or pending["id"] != args.id:
            raise ValueError("This question is no longer open. Check the current ID.")
        row = {"id": args.id, "closed": True}
    _publish(store / f"{size + 1:06}.json", row)
    return json.dumps({"id": row["id"]})


def _publish(path, row):
    # Readers ignore incomplete writes. Both publication operations fail if
    # another process already published this event number.
    payload = json.dumps(row, ensure_ascii=False).encode("utf8") + b"\n"
    tmp = path.with_name(f".{uuid4().hex}.pending")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(fd)
        if os.name == "nt":
            os.rename(tmp, path)  # Windows rename never replaces a destination.
            return
        os.link(tmp, path)
    except FileExistsError:
        raise ValueError("Notebook changed. Check the current question.") from None
    finally:
        tmp.unlink(missing_ok=True)
