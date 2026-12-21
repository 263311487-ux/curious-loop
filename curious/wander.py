"""Find one testable analogy in explicitly supplied Markdown notes."""

import re
from typing import NamedTuple

from . import interests

_HEADING = re.compile(r" {0,3}#{1,6}[ \t]+(.+)")
_FENCE = re.compile(r" {0,3}(\x60{3,}|~{3,})")
_TOKEN = re.compile(r"[a-zA-Z][\w.-]*", re.ASCII)
_HAN = re.compile(r"[\u3400-\u9fff]+")
_STOP = set("""
    about after also another before between both could each every example first from have
    into just like more most must need only other over same should some such than that
    their them then there these they this those time under very were what when where
    which while will with would your todo note notes test tests using data here much
    without does make results result across open question different through longer
    agent agents system model models file files text example project change
    这个 那个 这些 那些 可能 需要 可以 我们 他们 还是 一个 没有 已经 如何 是否
    如果 但是 以及 所以 然后 发现 问题 结果 变化 测试 数据 系统 时间 记录
    因为 通过 之间 使用 时候 现在 什么 这里 不同 需要一个 我们可以
""".split())


def _terms(line):
    for match in _TOKEN.finditer(line):
        word = match[0].lower().rstrip(".-")
        if 4 <= len(word) <= 48 and word not in _STOP and "." not in word:
            yield word, match.start()
    # Overlapping windows avoid a dictionary dependency for Chinese notes.
    for match in _HAN.finditer(line):
        for start in range(match.start(), match.end() - 1):
            for width in (4, 3, 2):
                if start + width <= match.end():
                    phrase = line[start:start + width]
                    if (phrase not in _STOP and phrase[0] not in "的在了会是也让与和着时有要"
                            and phrase[-1] not in "的在了会是也让与和着时有要"):
                        yield phrase, start


def _passages(lines, *, document=False):
    fence = None
    section = 0
    title = ""
    for number, line in enumerate(lines, 1):
        opening = _FENCE.match(line)
        if fence:
            if opening and opening[1].startswith(fence) and not line[opening.end():].strip():
                fence = None
            continue
        if opening:
            fence = opening[1]
            continue
        heading = _HEADING.match(line)
        if heading:
            section += 1
            title = heading[1].strip(" #\t")[:80]
        elif document:
            if not _SKIP.match(line):
                yield section, title, number, _NAV.sub(lambda m: " " * len(m[0]), line)
        elif title and not re.match(r"^\s*[-*]\s+\[[ xX]\]", line):
            # Link destinations, badges and inline HTML connect navigation, not ideas.
            clean = re.sub(r"<[^>]*>|https?://\S+|!?\[[^\]]*\]\([^)]*\)", lambda m: " " * len(m[0]), line)
            yield section, title, number, clean


def _excerpt(line: str, pos: int) -> str:
    begin = max(0, pos - 46)
    end = min(pos + 90, len(line))
    return ("…" if begin else "") + line[begin:end].strip() + ("…" if end < len(line) else "")


def discover(text: str, source: str, limit: int = 1) -> list[dict]:
    """Rank terms shared by two nonadjacent sections, preferring marked terms.

    Index the first 65,536 distinct candidates and continue checking them to
    the end of the document. Ignore terms appearing in three or more sections.
    """
    if not isinstance(text, str) or len(text.encode("utf-8")) > 1_048_576:
        raise ValueError("Expected Markdown text up to 1 MiB.")
    if not isinstance(source, str) or not source.strip():
        raise ValueError("Expected a source label.")
    lines = text.removeprefix("\ufeff").splitlines()
    index = {}
    for section, title, number, line in _passages(lines):
        for word, pos in _terms(line):
            if word not in index:
                if len(index) >= 65_536:
                    continue
                index[word] = []
            hits = index[word]
            if hits is None or (hits and hits[-1][0] == section):
                continue
            if len(hits) == 2:
                index[word] = None
                continue
            marked = pos > 0 and line[pos - 1] == "\x60" and line.startswith("\x60", pos + len(word))
            hits.append((section, title, number, pos, marked))

    by_pair = {}
    for word, hits in index.items():
        if not hits or len(hits) != 2:
            continue
        (a, title_a, i, x, marked_a), (b, title_b, j, y, marked_b) = hits
        if b - a < 2 or title_a.casefold() == title_b.casefold():
            continue
        if lines[i - 1].strip() == lines[j - 1].strip():
            continue
        strength = len(word) * (2 if not word.isascii() else 1)
        score = (int(marked_a) + int(marked_b), strength, b - a, -i, -j)
        pair = (title_a.casefold(), title_b.casefold())
        if pair not in by_pair or score > by_pair[pair][0]:
            by_pair[pair] = score, word, hits
    ranked = sorted(by_pair.values(), key=lambda item: item[0], reverse=True)
    return [_lead(lines, source, entry) for entry in ranked[:limit]]


def _lead(lines, source, entry):
    _, term, ((_, left, i, x, _), (_, right, j, y, _)) = entry
    first = _excerpt(lines[i - 1], x)
    second = _excerpt(lines[j - 1], y)
    return {
        "kind": "connection",
        "status": "open",
        "source": f"{source}:{i}",
        "question": f"Does “{term}” play the same role in “{left}” and “{right}”?",
        "observation": f"Only these two sections share “{term}” in the scanned notes.",
        "prediction": f"If the analogy holds, changing “{term}” should move both outcomes in the same direction.",
        "evidence": "The wording overlaps. Whether the underlying behavior matches is untested.",
        "next": f"Pick one before/after example of “{term}” in each section. Opposite outcomes challenge the analogy.",
        "steps": [
            {"label": f"{source}:{i}", "detail": f"“{first}”"},
            {"label": f"{source}:{j}", "detail": f"“{second}”"},
            {"label": "Check the analogy", "detail": "Define the term in both contexts. Drop the link if the meanings differ."},
        ],
    }


# Keep link text, reference definitions and task markers out of the comparison.
_SKIP = re.compile(r"^\s*(?:>\s*)*(?:(?:[-*+]|\d+[.)])\s+)?(?:\[[xX]\]|\[[^\[\]]+\]:)")
_NAV = re.compile(r"<[^<>]*>|(?:https?://|www\.)\S+|!?\[[^\[\]]*\](?:\([^)]*\)|\[[^\[\]]*\])", re.I)
_MARKED = re.compile(r"\x60([\w-][\w -]{0,46}[\w-])\x60")
_TAG = re.compile(r"(?<!\w)[#＃][\w-]+")
_SENTENCE_END = re.compile(r"(?<=[。！？])|(?<=[.!?])\s+|\Z")
_START = re.compile(r"(?<![\w-])(?=[\w-])|(?=[\u3400-\u9fff])", re.ASCII)
_CONTINUES = re.compile(r"[\w-]", re.ASCII)


class _Mention(NamedTuple):
    name: str
    number: int
    line: str
    pos: int
    signature: str
    marked: bool


def _sentences(text):
    for _, _, number, line in _passages(text.removeprefix("\ufeff").splitlines(), document=True):
        if not line.strip():
            continue
        plain = _TAG.sub(lambda m: " " * len(m[0]), line)
        start = 0
        for end in _SENTENCE_END.finditer(plain):
            if end.start() > start:
                yield number, line, start, plain[start:end.start()]
            start = end.end()


def _vocabulary(documents):
    # Count a marked phrase even in notes that omit its backticks. Group by
    # first character and width so each position costs at most 47 lookups.
    vocabulary = {}
    for name in sorted(documents):
        if "\x60" not in documents[name]:
            continue
        for _, _, _, sentence in _sentences(documents[name]):
            for match in _MARKED.finditer(sentence):
                term = match[1].casefold()
                if term not in _STOP and any(c.isalpha() for c in term):
                    widths = vocabulary.setdefault(term[0], {})
                    widths.setdefault(len(term), set()).add(term)
    return vocabulary


def _concepts(sentence, vocabulary):
    if vocabulary:
        for match in _START.finditer(sentence):
            pos = match.start()
            for size, phrases in vocabulary.get(sentence[pos].casefold(), {}).items():
                end = pos + size
                term = sentence[pos:end].casefold()
                if term in phrases and not (term[-1].isascii() and _CONTINUES.match(sentence, end)):
                    yield term, pos, pos > 0 and sentence[pos - 1] == "\x60" and sentence.startswith("\x60", end)
    for term, pos in _terms(sentence):
        yield term, pos, False


def _index_note(index, name, text, vocabulary):
    for number, line, start, sentence in _sentences(text):
        signature = re.sub(r"[\W_]+", "", sentence).casefold()
        for term, pos, marked in _concepts(sentence, vocabulary):
            if term not in index:
                if len(index) >= 65_536:
                    continue
                index[term] = []
            hits = index[term]
            if hits is None:
                continue
            if hits and hits[-1].name == name:
                if not marked or hits[-1].marked:
                    continue
                hits.pop()  # Prefer a later explicit mention in the same note.
            if len(hits) == 2:
                index[term] = None
                continue
            hits.append(_Mention(name, number, line, start + pos, signature, marked))


def across(documents: dict[str, str], limit: int = 12) -> list[dict]:
    """Suggest one untested analogy per pair of explicitly supplied notes.

    Index at most 65,536 concepts, continuing to check their document frequency
    through the final note. File order and blank lines do not decide ties.
    """
    if not isinstance(documents, dict) or not 2 <= len(documents) <= 12:
        raise ValueError("Choose 2–12 notes.")
    if type(limit) is not int or limit < 0:
        raise ValueError("Choose a nonnegative integer limit.")
    names = set()
    remaining = 1_048_576
    for name, text in documents.items():
        if (not isinstance(name, str) or not name.strip() or not name.isprintable()
                or name in (".", "..") or re.search(r"[/\\:]", name) or name.casefold() in names):
            raise ValueError("Choose distinct, printable basenames.")
        names.add(name.casefold())
        if not isinstance(text, str) or len(text) > remaining:
            raise ValueError("Expected Markdown totaling at most 1 MiB.")
        remaining -= len(text.encode("utf-8"))
        if remaining < 0:
            raise ValueError("Expected Markdown totaling at most 1 MiB.")

    vocabulary = _vocabulary(documents)
    index = {}
    for name in sorted(documents):
        _index_note(index, name, documents[name], vocabulary)
    best = {}
    for term, hits in index.items():
        if not hits or len(hits) != 2:
            continue
        a, b = hits
        if a.signature == b.signature:
            continue
        pair = (a.name, b.name)
        score = (a.marked + b.marked, len(term) * (1 if term.isascii() else 2))
        if pair not in best or score > best[pair][0]:
            best[pair] = score, term, hits
    ranked = sorted(best.values(), key=lambda row: row[0], reverse=True)
    return [_across_lead(term, hits) for _, term, hits in ranked[:limit]]


def _across_lead(term, hits):
    left, right = (hit.name for hit in hits)
    steps = [{"label": f"{name}:{number}", "detail": f"“{_excerpt(line, pos)}”"}
             for name, number, line, pos, _, _ in hits]
    tags = interests.topics({"status": "open", "question": " ".join(s["detail"] for s in steps)})
    observation = f"Only these two notes share “{term}” in the scanned passages."
    if tags:
        observation += " " + " ".join("#" + tag for tag in tags)
    return {
        "kind": "connection", "status": "open", "source": steps[0]["label"],
        "question": f"Does changing “{term}” move outcomes in the same direction in “{left}” and “{right}”?",
        "observation": observation,
        "prediction": f"With other inputs fixed, increasing “{term}” will raise both measures or lower both.",
        "evidence": "The wording overlaps. The predicted effect is untested.",
        "next": ("Choose a measure for each note and compare low and high settings. "
                 "Opposite effects or no change challenge the analogy."),
        "steps": [*steps, {"label": "Check the analogy",
                           "detail": "Define the term in both contexts. Drop the link if the meanings differ."}],
    }
