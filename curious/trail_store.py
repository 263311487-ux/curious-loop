"""Shared append-only storage for trail and resume, separate from the text notebook."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re

from . import scope, thought, trail
from .inquiry import _unique


def _private(directory):
    scope._directory(directory)
    if os.name == "posix":
        info = directory.stat()
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("Use a private directory owned by your account (0700)")


def _location(directory, namespace="trail"):
    root = Path.cwd()
    _private(directory)
    folder = directory.resolve(strict=True)
    if folder.is_relative_to(root) or root.is_relative_to(folder):
        raise ValueError("Choose a private directory separate from the project")
    info = root.stat()
    identity = [os.path.normcase(str(root)), info.st_dev, info.st_ino]
    key = sha256(json.dumps(identity).encode()).hexdigest()
    return folder / f"{namespace}-{key}"


def _entry(store, number, turn):
    data = [store.name, number, turn]
    payload = json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
    return dict(turn=turn, checksum=sha256(payload).hexdigest())


def _load(store, *, max_turns, limit):
    if not os.path.lexists(store):
        return [], 0
    _private(store)
    count = 0
    for path in store.iterdir():
        if re.fullmatch(r"\.[a-f0-9]{32}\.pending", path.name):
            continue
        if not re.fullmatch(r"[0-9]{3}\.json", path.name) or count >= max_turns:
            raise ValueError("Unexpected entry in history directory")
        count += 1
    turns = []
    size = 0
    for i in range(1, count + 1):
        path = store / f"{i:03}.json"
        before = path.lstat()
        size += before.st_size
        if not scope._plain(before) or size > limit:
            raise ValueError(f"Expected plain history entries totaling at most {limit:,} bytes")
        with open(path, "rb", opener=scope._open) as stream:
            info = os.fstat(stream.fileno())
            if not scope._plain(info) or not os.path.samestat(before, info):
                raise ValueError("History entry changed during read")
            raw = stream.read(before.st_size + 1)
        if len(raw) != before.st_size:
            raise ValueError("History entry changed size")
        row = json.loads(raw.decode("utf8"), object_pairs_hook=_unique)
        if (not isinstance(row, dict) or set(row) != {"turn", "checksum"}
                or not isinstance(row["turn"], dict)
                or row != _entry(store, i, row["turn"])):
            raise ValueError("Damaged or misplaced history entry")
        turns.append(row["turn"])
    return turns, size


def _append(store, number, turn, size, limit):
    entry = _entry(store, number, turn)
    if size + len(json.dumps(entry, ensure_ascii=False).encode("utf8")) + 1 > limit:
        raise ValueError(f"Limit the stored history to {limit:,} bytes including entry metadata")
    store.mkdir(mode=0o700, exist_ok=True)
    _private(store)
    thought._publish(store / f"{number:03}.json", entry)


def run(directory, stream):
    store = _location(directory)
    history, size = _load(store, max_turns=trail.MAX_TURNS, limit=trail.LIMIT)
    state = trail.trail(history)
    if stream is None:
        return state | dict(snapshot=True)
    turn = trail.read(stream)
    if isinstance(turn, dict) and set(turn) == {"calibration"} and history:
        trial = trail._normalize([turn])[0]
        if trial != history[0]:
            raise ValueError("Calibration must be the original first turn")
        turn = {"records": []}
    # A retry (even of a large batch) consumes no additional space or turn.
    if isinstance(turn, dict) and set(turn) == {"records"}:
        known = {r["id"]: r for t in history for r in t.get("records", [])}
        rows = trail._normalize([turn])[0]["records"]
        turn = dict(records=[r for r in rows if known.get(r["id"]) != r])
    if turn == {"records": []} or (isinstance(turn, dict) and "dismiss" in turn and turn in history):
        fields = ("at", "records", "map", "dismissed", "calibration_records")
        return {k: state[k] for k in fields if k in state} | dict(action="quiet")
    result = trail.trail(history + [turn])
    _append(store, len(history) + 1, turn, size, trail.LIMIT)
    return result
