"""Opt-in project history for questions that span separate host sessions."""

from . import resume, trail_store

LIMIT = 4 * 1024 * 1024


def run(directory, stream):
    """Read a snapshot or commit only the new events in one validated turn."""
    store = trail_store._location(directory, "resume")
    history, size = trail_store._load(store, max_turns=resume.MAX_TURNS, limit=LIMIT)
    if stream is None:
        return resume.resume(history) | dict(updates=[], snapshot=True)
    turn = resume.compact(history, resume.read(stream))
    if turn is None:
        return resume.resume(history) | dict(updates=[])
    result = resume.resume(history + [turn])
    trail_store._append(store, len(history) + 1, turn, size, LIMIT)
    return result
