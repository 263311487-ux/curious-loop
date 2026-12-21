"""Small, explicit bilingual cues used to screen cross-note comparisons."""

from bisect import bisect_left
from importlib.resources import files
import json
import re


_WORDS = json.loads(files("curious").joinpath("data").joinpath("signals.json").read_text(encoding="utf8"))
LEGACY = set(_WORDS["legacy"].split())
_CHANGE = set(_WORDS["cues"].split())
_HAN_CHANGE = _WORDS["han"].split()
_CALENDAR = _WORDS["calendar"].split()
_GENERIC = set(_WORDS["plain"].split() + _CALENDAR)
_SEPARATORS = _GENERIC | _CHANGE | set(_WORDS["separate"].split())
_HAN_BREAK = re.compile("|".join(_HAN_CHANGE) + "|[" + _WORDS["hanBreak"] + "]")
_WORD = re.compile(r"[a-zA-Z][a-zA-Z0-9_-]{1,47}")
_MEASURE = re.compile(_WORDS["measure"], re.I | re.ASCII)
_CUE = re.compile(r"\b(?:" + "|".join(_WORDS["cues"].split()) + r")\b|" + "|".join(_HAN_CHANGE),
                  re.ASCII | re.I)
_QUANTITIES = re.compile("|".join(_WORDS["hanNouns"].split()))
_RUN = re.compile(r"[\u3400-\u9fff]+")


def cues(sentence):
    """A distant cue or one in a different sentence cannot support a comparison."""
    positions = set()
    for pattern in (_CUE, _MEASURE):
        for match in pattern.finditer(sentence):
            positions.add(match.start())
    return sorted(positions)


def nearby(positions, start, term):
    # Bound the window even on a long line.
    index = bisect_left(positions, start - 36)
    return index < len(positions) and positions[index] < start + len(term) + 36


def informative(term):
    if term in _GENERIC or term in _CHANGE or _CUE.search(term):
        return False
    if _RUN.search(term):
        return not _HAN_BREAK.search(term) and not any(
            word in term for word in _CALENDAR)
    return any(part not in _SEPARATORS for part in term.split())


def dimensions(sentence):
    """Consider two-character dimensions omitted by the older loose matcher."""
    for match in _QUANTITIES.finditer(sentence):
        yield match[0], match.start(), False


def phrases(sentence):
    """Try compact unmarked compounds as well as the legacy one-word matches."""
    yield from dimensions(sentence)
    words = []
    for match in _WORD.finditer(sentence):
        text = match[0].lower()
        if text in _SEPARATORS:
            words.clear()
            continue
        if words and sentence[words[-1].end():match.start()] != " ":
            words.clear()
        words.append(match)
        words = words[-3:]
        for n in range(2, len(words) + 1):
            pos = words[-n].start()
            if match.end() - pos <= 48:
                yield sentence[pos:match.end()].lower(), pos, False
    for match in _RUN.finditer(sentence):
        for start in range(match.start(), match.end() - 4):
            for size in range(5, min(8, match.end() - start + 1)):
                term = sentence[start:start + size]
                if not _HAN_BREAK.search(term):
                    yield term, start, False
