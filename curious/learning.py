"""Learn which kinds of checks improve later forecasts. No storage or model calls."""

from math import fsum

HALF_LIFE = 4
REVISIT = 8


def _exact(row, keys):
    if not isinstance(row, dict) or set(row) != set(keys.split()):
        raise ValueError(f"Expected exactly {keys}")


def _identifier(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 64 or not value.isidentifier():
        raise ValueError("Use short identifiers for topics, checks and samples")
    return value


def _unique(value, seen):
    if _identifier(value) in seen:
        raise ValueError("Each check and feedback sample needs a distinct ID")
    seen.add(value)


def _gain(sample, seen):
    _exact(sample, "id before after outcome")
    _unique(sample["id"], seen)
    before, after, y = sample["before"], sample["after"], sample["outcome"]
    if (type(y) is not bool or any(type(p) not in (float, int) or not 0 <= p <= 1
                                   for p in (before, after))):
        raise ValueError("Supply two probabilities in [0,1] and a verified boolean outcome")
    return (before - y) ** 2 - (after - y) ** 2


def _history(experience):
    _exact(experience, "round lessons")
    now, lessons = experience["round"], experience["lessons"]
    if type(now) is not int or not 1 <= now <= 1_000_000_000:
        raise ValueError("Use a positive round number up to 1000000000")
    if not isinstance(lessons, list) or len(lessons) > 64:
        raise ValueError("Supply at most 64 completed lessons")
    previous, seen, history = 0, set(), {}
    for lesson in lessons:
        _exact(lesson, "round topic check_id samples")
        t, samples = lesson["round"], lesson["samples"]
        if type(t) is not int or not previous < t < now:
            raise ValueError("Supply strictly increasing past rounds only")
        previous = t
        topic = _identifier(lesson["topic"])
        _unique(lesson["check_id"], seen)
        if not isinstance(samples, list) or not 1 <= len(samples) <= 32:
            raise ValueError("Use 1–32 fresh feedback samples per completed check")
        gain = fsum(_gain(row, seen) for row in samples) / len(samples)
        history.setdefault(topic, []).append((now - t, gain))
    return history


def _estimate(records):
    if not records:
        return dict(mode="try", checks=0, progress=None)
    weights = [2 ** (-(age - 1) / HALF_LIFE) for age, _ in records]
    # One neutral prior check. Every batch has equal initial weight.
    signal = fsum(w * delta for w, (_, delta) in zip(weights, records))
    progress = signal / (1 + fsum(weights))
    age = records[-1][0]
    if age >= REVISIT:
        mode = "revisit"
    elif len(records) >= 2 and progress <= 0:
        mode = "pause"
    else:
        mode = "follow"
    return dict(mode=mode, checks=len(records), progress=progress, age=age)


def profile(experience, topics):
    history = _history(experience)
    return {topic: _estimate(history.get(topic, [])) for topic in sorted(topics)}


def choose(good, candidates, estimates):
    """Use the existing information threshold first. Compare progress across topics."""
    def estimate(item):
        return estimates[candidates[item[1]]["topic"]]

    def priority(item):
        row = estimate(item)
        if row["mode"] == "try":
            return (2, 0, item[0])
        if row["mode"] == "revisit":
            return (1, row["age"], item[0])
        return (0, row["progress"], item[0])

    eligible = (item for item in good if estimate(item)["mode"] != "pause")
    return max(eligible, key=priority, default=None)


def forecast_pair(observations, checked, contexts):
    """Freeze both predictions before the host reveals any feedback outcomes.

    checked is the one verified observation. contexts maps fresh local IDs to
    context flags for this topic. The host owns disjoint IDs and batch selection.
    """
    from .drive import WINDOW, _validate, predict

    _validate(observations, [], 0)
    _validate([checked], [], 0)
    if not isinstance(contexts, dict) or not 1 <= len(contexts) <= 32:
        raise ValueError("Supply 1–32 feedback contexts keyed by fresh ID")
    topic = checked["topic"]
    rows = [row for row in observations if row["topic"] == topic][-WINDOW:]
    return [dict(id=_identifier(key), before=predict(rows, topic, x),
                 after=predict(rows + [checked], topic, x)) for key, x in contexts.items()]


def demo(fast_a=True, fast_b=False):
    """Two independent production lines. Change only their later outcomes."""
    from .drive import decide

    history = [dict(topic=k, context=dict(cache=v, batch=v), outcome=v)
               for k in ("A", "B") for v in [True, False] * 8]
    candidates = [dict(topic=k, context=dict(cache=True, batch=False), cost=0.04) for k in ("A", "B")]
    fresh = dict(cache=False, batch=True)
    lessons = []
    for t, outcome in enumerate((fast_a, fast_b), 1):
        choice = decide(history, candidates, 0.04, experience=dict(round=t, lessons=lessons))
        offer = candidates[choice["index"]]
        topic = offer["topic"]
        observed = dict(topic=topic, context=offer["context"], outcome=True)
        sample, = forecast_pair(history, observed, {f"fresh_{t}": fresh})
        sample["outcome"] = outcome
        lessons.append(dict(round=t, topic=topic, check_id=f"lookup_{t}", samples=[sample]))
    request = dict(observations=history, candidates=candidates, budget=0.04,
                   experience=dict(round=3, lessons=lessons))
    decision = decide(**request)
    return dict(simulated=True, lessons=lessons, gains=[_gain(row["samples"][0], set()) for row in lessons],
                next_topic=candidates[decision["index"]]["topic"], decision=decision)
