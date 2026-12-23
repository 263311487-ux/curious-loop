"""Choose one informative binary observation. No I/O or model calls in decide()."""

import json
from math import exp, fsum, isfinite, lgamma, log, log2

from . import learning
from .inquiry import _unique

WINDOW = 64
ERROR = 0.05
MIN_GAIN = 0.01


def _amount(value, name):
    if type(value) not in (int, float) or not 0 <= value <= 1_000_000 or not isfinite(value):
        raise ValueError(f"Use a finite number between 0 and 1000000 for {name}")
    return value


def _name(name):
    if not isinstance(name, str) or not 1 <= len(name) <= 64 or not name.isidentifier():
        raise ValueError("Use a short identifier for each topic and flag (1–64 characters)")
    return name


def _validate(observations, candidates, budget):
    _amount(budget, "budget")
    keys = {}
    for rows, field, limit in ((observations, "outcome", 512), (candidates, "cost", 64)):
        if not isinstance(rows, list) or len(rows) > limit:
            raise ValueError(f"Expected a list with at most {limit} {field} records")
        for row in rows:
            if not isinstance(row, dict) or set(row) != {"topic", "context", field}:
                raise ValueError(f"Expected exactly topic, context and {field}")
            topic, x = _name(row["topic"]), row["context"]
            if not isinstance(x, dict) or not 1 <= len(x) <= 8:
                raise ValueError("Use 1–8 boolean context flags")
            for k, v in x.items():
                _name(k)
                if type(v) is not bool:
                    raise ValueError("Use true or false for every flag")
            if set(x) != keys.setdefault(topic, set(x)):
                raise ValueError("Use the same flags throughout a topic")
            if field == "cost":
                if _amount(row["cost"], field) <= 0:
                    raise ValueError("Assign a positive cost to every check")
            elif type(row[field]) is not bool:
                raise ValueError("Expected a boolean outcome")


def _fit(rows, flags):
    """Three families with equal prior mass. Integrate the independent rate out."""
    n = len(rows)
    yes = sum(row["outcome"] for row in rows)
    # Probability of this particular ordered sequence under a Beta(1,1) rate.
    base = lgamma(yes + 1) + lgamma(n - yes + 1) - lgamma(n + 2)
    models = [("base rate", base, None, (yes + 1) / (n + 2))]
    for key in (None, *sorted(flags)):
        hits = sum(row["outcome"] == (row["context"][key] if key else True) for row in rows)
        for invert in (False, True):
            matches = n - hits if invert else hits
            weight = matches * log(1 - ERROR) + (n - matches) * log(ERROR)
            weight -= log(2 * (len(flags) if key else 1))
            label = ("not " if invert else "") + key if key else ("always false" if invert else "always true")
            models.append((label, weight, key, invert))
    peak = max(weight for _, weight, _, _ in models)
    norm = fsum(exp(weight - peak) for _, weight, _, _ in models)
    return [(label, exp(weight - peak) / norm, key, param) for label, weight, key, param in models]


def _forecasts(models, context):
    for name, mass, flag, param in models:
        if type(param) is bool:
            value = context[flag] if flag else True
            probability = ERROR if value == param else 1 - ERROR
        else:
            probability = param
        yield name, mass, probability


def _entropy(p):
    return -p * log2(p) - (1 - p) * log2(1 - p)


def _score(models, context):
    forecasts = list(_forecasts(models, context))
    mean = fsum(w * p for _, w, p in forecasts)
    # I(model identity ; outcome | observations, context).
    gain = _entropy(mean) - fsum(w * _entropy(p) for _, w, p in forecasts)
    return mean, max(0.0, gain), forecasts


def predict(observations, topic, context):
    """Host-side forecast for a fresh case. Its outcome must still be hidden."""
    _validate(observations, [{"topic": topic, "context": context, "cost": 1}], 1)
    rows = [row for row in observations if row["topic"] == topic][-WINDOW:]
    return _score(_fit(rows, context), context)[0]


def _contrast(forecasts):
    # Show the pair contributing most to weighted disagreement, even when the
    # two most probable explanations by themselves make the same prediction.
    def disagreement(pair):
        (_, w, p), (_, v, q) = pair
        return w * v * (p - q) ** 2

    pairs = ((a, b) for a in forecasts for b in forecasts if a[2] > b[2])
    return [{"rule": name, "weight": round(mass, 8), "p_true": round(p, 8)}
            for name, mass, p in max(pairs, key=disagreement)]


def decide(observations, candidates, budget=1.0, *, experience=None):
    """Rank only offers within budget. Outcomes stay with the host until observed."""
    _validate(observations, candidates, budget)
    estimates = None
    if experience is not None:
        estimates = learning.profile(experience, {c["topic"] for c in candidates if c["cost"] <= budget})
    if not candidates:
        return {"action": "stop", "reason": "no_candidates"}
    models, choices = {}, []
    for index, candidate in enumerate(candidates):
        if candidate["cost"] > budget:
            continue
        topic, x = candidate["topic"], candidate["context"]
        if topic not in models:
            rows = [row for row in observations if row["topic"] == topic][-WINDOW:]
            models[topic] = _fit(rows, x)
        mean, gain, forecasts = _score(models[topic], x)
        choices.append((gain - candidate["cost"], index, gain, mean, forecasts))
    if not choices:
        return {"action": "stop", "reason": "budget"}
    good = [choice for choice in choices if choice[2] >= MIN_GAIN and choice[0] > 0]
    if not good:
        return {"action": "stop", "reason": "low_gain",
                "max_gain_bits": round(max(choice[2] for choice in choices), 8)}
    if estimates is None:
        selected = max(good, key=lambda c: c[0])
    else:
        selected = learning.choose(good, candidates, estimates)
        if selected is None:
            return {"action": "stop", "reason": "no_progress", "learning": estimates}
    utility, index, gain, mean, forecasts = selected
    candidate = candidates[index]
    contrast = _contrast(forecasts)
    settings = ", ".join(f"{k}={str(v).lower()}" for k, v in sorted(candidate["context"].items()))
    question = f"Will {candidate['topic']} be true when {settings}?"
    result = {"action": "check", "index": index, "question": question,
              "p_true": round(mean, 8), "contrast": contrast, "cost": candidate["cost"],
              "gain_bits": round(gain, 8), "net_bits": round(utility, 8)}
    if estimates is not None:
        result["learning"] = estimates
    return result


def request(stream):
    raw = getattr(stream, "buffer", stream).read(262145)
    if isinstance(raw, str):
        raw = raw.encode("utf8")
    if len(raw) > 262144:
        raise ValueError("Limit the input to 256 KiB")
    data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique)
    required = {"observations", "candidates"}
    if (not isinstance(data, dict) or not required <= set(data) <= required | {"budget", "experience"}
            or "experience" in data and data["experience"] is None):
        raise ValueError("Supply observations, candidates and optional budget and experience")
    return decide(**data)


def demo():
    """A small simulator. Only the chosen observation reaches the next pass."""
    rows = []
    offers = []
    for topic in ("lamp", "static", "fast"):
        for i in range(16):
            flag = i % 2 == 0
            x = {"cache": flag, "batch": flag if topic == "fast" else i % 4 < 2}
            y = {"lamp": True, "static": i % 8 < 4, "fast": flag}[topic]
            rows.append({"topic": topic, "context": x, "outcome": y})
        for cache, batch in ((True, True), (True, False), (False, True), (False, False)):
            offers.append({"topic": topic, "context": {"cache": cache, "batch": batch}, "cost": 0.04})
    trace = []
    budget = 0.12
    while True:
        step = decide(rows, offers, budget)
        trace.append(step)
        if step["action"] == "stop":
            break
        offer = offers.pop(step["index"])
        x = offer["context"]
        y = {"lamp": True, "static": len(trace) % 2 == 0, "fast": x["cache"]}[offer["topic"]]
        rows.append({"topic": offer["topic"], "context": x, "outcome": y})
        step["observed"] = y
        budget = round(budget - offer["cost"], 8)
    return {"simulated": True, "initial_observations": 48, "trace": trace}
