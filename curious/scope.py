"""Select a bounded set of top-level inputs for a single local exploration."""

import os
from pathlib import Path
import stat

from .engine import MAX_INPUT


def _linked(info):
    return (stat.S_ISLNK(info.st_mode) or
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _directory(root):
    # Check each component before looking below it. resolve() would hide links.
    absolute = root.absolute()
    for part in (*reversed(absolute.parents), absolute):
        info = part.lstat()
        if _linked(info) or not stat.S_ISDIR(info.st_mode):
            raise ValueError("Choose a directory without symlinks, junctions or reparse points in its path")


def _supported(name):
    if name.startswith(".") or not name.isprintable() or ":" in name or "\\" in name:
        return False
    key = name.casefold()
    return key == "package.json" or key.endswith((".md", ".csv"))


def _plain(info):
    return (stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and not _linked(info)
            and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_HIDDEN)


def scan(root: Path) -> list[Path]:
    """List eligible names without opening any files or entering subdirectories."""
    selected = {}
    notes = tables = note_bytes = 0
    try:
        _directory(root)
        with os.scandir(root) as entries:
            for count, entry in enumerate(entries, 1):
                if count > 4096:
                    raise ValueError("Choose a smaller directory with at most 4096 top-level entries")
                if not _supported(entry.name):
                    continue
                path = root / entry.name
                info = path.lstat()
                if not _plain(info):
                    continue
                if info.st_size > MAX_INPUT:
                    raise ValueError(f"Use files up to 1 MiB each. Too large: {entry.name}")
                key = entry.name.casefold()
                if key in selected:
                    raise ValueError("Choose files with distinct names, ignoring case")
                selected[key] = path
                if key.endswith(".md"):
                    notes += 1
                    note_bytes += info.st_size
                    if notes > 12 or note_bytes > MAX_INPUT:
                        raise ValueError("Choose at most 12 Markdown files totaling at most 1 MiB")
                elif key.endswith(".csv"):
                    tables += 1
                    if tables > 8:
                        raise ValueError("Choose at most 8 CSV files")
    except OSError as exc:
        raise ValueError("Choose an existing, readable directory and retry the scan") from exc
    return [selected[key] for key in sorted(selected)]


def _open(name, flags):
    return os.open(name, flags | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))


def read(path: Path) -> str:
    """Recheck a selected file and verify its identity before reading any bytes."""
    if not _supported(path.name):
        raise ValueError("Choose a visible Markdown, CSV or package.json file")
    try:
        _directory(path.parent)
        before = path.lstat()
        if not _plain(before):
            raise ValueError(f"Choose a visible, regular file without links: {path.name}")
        if before.st_size > MAX_INPUT:
            raise ValueError(f"{path.name} exceeds 1 MiB")
        with open(path, "rb", opener=_open) as stream:
            opened = os.fstat(stream.fileno())
            if (not _plain(opened) or not os.path.samestat(before, opened)
                    or before.st_size != opened.st_size):
                raise ValueError("The selected file changed. Retry the scan")
            data = stream.read(MAX_INPUT + 1)
        if len(data) != before.st_size:
            raise ValueError("The selected file changed size. Retry the scan")
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Use UTF-8 for {path.name}") from exc
    except OSError as exc:
        raise ValueError(f"Check that {path.name} is readable and retry the scan") from exc
