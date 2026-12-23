"""Replay an ordered project history, including withdrawals and changes of direction."""

from random import Random

from .goals import BATCH, GAIN, HITS
from .progress import Progress
from .trail import LIMIT, read
from .watch import _name, _record

MAX_TURNS = 64
MAX_EVENTS = 2048
TURN_SIZE = 512
WINDOW = 3 * BATCH


def _turn(turn, seen, dismissed):
    """Validate before deduplication. No-op retries must not move the window."""
    if not isinstance(turn, dict) or set(turn) not in ({"events"}, {"dismiss"}):
        raise ValueError("Supply one events array or one explicitly dismissed flag")
    if "dismiss" in turn:
        flag = turn["dismiss"]
        if not _name(flag) or not seen or flag not in next(iter(seen.values())):
            raise ValueError("Dismiss a known flag by name")
        if flag in dismissed:
            return None
        dismissed.add(flag)
        return dict(dismiss=flag)
    events = turn["events"]
    if not isinstance(events, list) or len(events) > TURN_SIZE:
        raise ValueError("Use at most 512 events per turn")
    rows = [r for r in events if _record(seen, r, limit=MAX_EVENTS)]
    return dict(events=rows) if rows else None


def _validate(turns):
    if not isinstance(turns, list) or len(turns) > MAX_TURNS:
        raise ValueError("Use up to 64 turns")


def compact(history, turn):
    """Return the new evidence only. The file-backed caller appends it after replay."""
    _validate(history)
    seen, dismissed = {}, set()
    for previous in history:
        _turn(previous, seen, dismissed)
    return _turn(turn, seen, dismissed)


class _Session:
    def __init__(self):
        self.progress = Progress(GAIN, limit=MAX_EVENTS)
        self.block = []
        self.seen = 0
        self.turns = 0
        self.asked = {}
        self.dismissed = set()
        self.pending = None
        self.forecast = None

    @property
    def status(self):
        if self.turns == MAX_TURNS or self.seen == MAX_EVENTS:
            return "complete"
        if self.seen < WINDOW:
            return "learning"
        return "waiting" if self.pending else "quiet"

    def _allow(self, row, xs, ys):
        """Screen all pairs before ranking so a muted winner cannot hide a runner-up."""
        pair = row["source"], row["target"]
        if self.dismissed.intersection(pair):
            return False
        prior = self.asked.get(pair)
        if not prior:
            return True
        at, direction, reopened = prior
        if reopened or self.seen - at < WINDOW or direction == row["direction"]:
            return False
        # Confirm the new sign on both training and selection data. The progress
        # policy already checked the latter. A separate batch will review it.
        same = row["direction"] == "same"
        return sum((x == y) == same for x, y in zip(xs, ys)) >= HITS

    def _boundary(self):
        rows, self.block = self.block, []
        now = {k: [r[k] for r in rows[::2]] for k in rows[0]}
        later = {k: [r[k] for r in rows[1::2]] for k in rows[0]}
        updates = []
        if self.forecast:
            review = self.forecast.review(now, later)
            review["reopened"] = self.pending["reopened"]
            updates.append(review)
            self.pending = self.forecast = None
        if self.status == "complete":
            return updates
        bet, ask = self.progress.select(self.seen, now, later, set(), allow=self._allow)
        if ask:
            pair = bet.source, bet.target
            prior = self.asked.get(pair)
            ask["reopened"] = prior is not None
            if prior:
                ask["previous_at"], ask["previous_direction"] = prior[:2]
            self.asked[pair] = self.seen, ask["direction"], ask["reopened"]
            self.pending, self.forecast = ask, bet
            updates.append(ask)
        return updates

    def apply(self, turn):
        if turn is None:
            return []
        self.turns += 1
        if "dismiss" in turn:
            flag = turn["dismiss"]
            self.dismissed.add(flag)
            # Always honor a dismissal. At capacity no unrelated question can
            # receive another observation, so expire it without a verdict.
            if self.forecast and (flag in (self.forecast.source, self.forecast.target)
                                  or self.status == "complete"):
                self.pending = self.forecast = None
            return [dict(action="dismissed", at=self.seen, target=flag)]
        updates = []
        for event in turn["events"]:
            self.seen += 1
            self.block.append(event["facts"])
            if len(self.block) == BATCH:
                updates.extend(self._boundary())
        return updates


def resume(turns):
    """Emit only actions from the final turn. Pending is a snapshot, never an alert."""
    _validate(turns)
    session = _Session()
    seen, dismissed = {}, set()
    updates = []
    for turn in turns:
        updates = session.apply(_turn(turn, seen, dismissed))
    if session.status == "complete" and session.pending:
        raise ValueError("The last turn must finish the pending review or explicitly dismiss its topic")
    return dict(seen=session.seen, status=session.status, updates=updates,
                pending=session.pending, dismissed=sorted(session.dismissed))


def request(stream):
    data = read(stream)
    if not isinstance(data, dict) or set(data) != {"turns"}:
        raise ValueError("Supply only turns")
    return resume(data["turns"])


def simulated(scenario="reverse"):
    """Simulated jobs. Only the outcomes after 256 differ between reverse and stable."""
    if scenario not in ("reverse", "stable", "dismiss"):
        raise ValueError("Choose reverse, stable or dismiss")
    rng = Random(29)
    events = []
    for i in range(7 * BATCH):
        facts = dict(backlog=rng.random() < 0.5, on_time=rng.random() < 0.5)
        if i >= BATCH and i % 2:
            same = scenario != "stable" and i >= 4 * BATCH
            matched = same != (i % BATCH in (9, 41))
            facts["on_time"] = events[-1]["facts"]["backlog"] == matched
        events.append(dict(id=f"job_{i + 1}", facts=facts))
    turns = [dict(events=events[i:i + BATCH]) for i in range(0, len(events), BATCH)]
    if scenario == "dismiss":
        turns.insert(3, dict(dismiss="on_time"))
    return turns


def demo(scenario):
    """Short CLI timeline. Every decision sees only its prefix."""
    turns = simulated(scenario)
    frames = []
    for i in range(1, len(turns) + 1):
        result = resume(turns[:i])
        keys = ("at", "action", "target", "direction", "reopened", "question", "review_at", "verdict")
        updates = [{k: u[k] for k in keys if k in u} for u in result["updates"]]
        frames.append(dict(seen=result["seen"], status=result["status"], updates=updates))
    return dict(simulated=True, scenario=scenario, turns=frames)
