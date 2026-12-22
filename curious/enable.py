"""Install a small, visible curiosity routine in one project's startup instructions."""

from datetime import datetime, timezone
from importlib.resources import files
import os
from pathlib import Path

from . import scope

START = "<!-- curious-loop:start -->"
END = "<!-- curious-loop:end -->"
LIMIT = 32 * 1024


def block():
    body = files("curious").joinpath("data").joinpath("wonder.md").read_text(encoding="utf8")
    return f"{START}\n{body.strip()}\n{END}\n"


def _target(project, host):
    scope._directory(project)
    if host == "codex":
        if os.path.lexists(project / "AGENTS.override.md"):
            raise ValueError("AGENTS.override.md takes precedence here. Review the routine manually.")
        return project / "AGENTS.md"
    if host != "claude":
        raise ValueError("Choose codex or claude")
    path = project / "CLAUDE.md"
    if not os.path.lexists(path) and os.path.lexists(project / "AGENTS.md"):
        raise ValueError("Creating CLAUDE.md could hide AGENTS.md. Review the existing instructions first.")
    return path


def _read(path):
    info = path.lstat()
    if not scope._plain(info) or info.st_size > LIMIT:
        raise ValueError(f"Choose a regular, unlinked {path.name} of at most 32 KiB")
    with open(path, "rb", opener=scope._open) as stream:
        opened = os.fstat(stream.fileno())
        if not scope._plain(opened) or not os.path.samestat(info, opened):
            raise ValueError("The instructions changed during preview. Retry.")
        data = stream.read(LIMIT + 1)
    if len(data) != info.st_size or b"\0" in data:
        raise ValueError("Expected a stable UTF-8 instruction file")
    return data, info


def _backup(project, directory, name, data):
    if directory is None:
        raise ValueError(f"{name} already exists. Supply --backup-dir with an existing private "
                         "directory outside the project to append. Use --preview to review first.")
    scope._directory(directory)
    if directory.resolve().is_relative_to(project.resolve()):
        raise ValueError("Choose a private backup directory outside the project")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    path = directory / f"{name}.{stamp}.bak"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
    if path.read_bytes() != data:
        raise ValueError("Backup verification failed. No instructions changed.")
    return path


def enable(project: Path, host="codex", *, preview=False, backup_dir=None):
    path = _target(project, host)
    existed = os.path.lexists(path)
    before, info = _read(path) if existed else (b"", None)
    text = before.decode("utf-8-sig").replace("\r\n", "\n")
    content = block()
    if START in text or END in text:
        if (text.count(START) == text.count(END) == 1
                and f"\n{content}" in f"\n{text}\n"):
            return f"Already enabled in {path}. Start a new project chat."
        raise ValueError("Found an edited, partial or duplicate Curious Loop block. Review it manually.")
    addition = ("\n\n" if text else "") + content
    if b"\r\n" in before:
        addition = addition.replace("\n", "\r\n")
    data = addition.encode("utf8")
    if len(before) + len(data) > LIMIT:
        raise ValueError(f"Combined {path.name} would exceed 32 KiB. Review the instructions manually.")
    if preview:
        verb = "Append to" if existed else "Create"
        return f"{verb} {path} in this project. Preview only.\n\n{content}"
    if existed:
        backup = _backup(project, backup_dir, path.name, before)
        print(f"Verified backup at {backup}")
        # Never truncate the existing file. Check the opened descriptor before appending.
        _target(project, host)
        flags = os.O_RDWR | os.O_APPEND | getattr(os, "O_BINARY", 0)
        with os.fdopen(scope._open(path, flags), "r+b") as stream:
            now = os.fstat(stream.fileno())
            if (not scope._plain(now) or not os.path.samestat(info, now)
                    or stream.read(LIMIT + 1) != before):
                raise ValueError("The instructions changed during backup. Retry.")
            stream.seek(0, os.SEEK_END)
            stream.write(data)
    else:
        with path.open("xb") as stream:
            stream.write(data)
    if _read(path)[0] != before + data:
        raise ValueError("Could not verify the installed instructions. Inspect the file before retrying.")
    return f"Enabled in {path}. Start a new project chat. No background service or private notebook was added."
