"""Estimate the repeatability of an observation from separate, earlier pairs."""

from math import sqrt

from . import drive

MIN_PAIRS = 8
Z = 1.6448536269514722  # one-sided 95% normal quantile


def _evidence(rows, target, conditions):
    matches = pairs = positives = 0
    for i in range(0, len(rows), 2):
        first, second = rows[i:i + 2]
        if first["conditions"] == conditions:
            pairs += 1
            positives += first["results"][target]
            matches += first["results"][target] == second["results"][target]
    lower = None
    if pairs:
        p = matches / pairs
        margin = Z * sqrt(p * (1 - p) / pairs + Z ** 2 / (4 * pairs ** 2))
        lower = max(0.0, (p + Z ** 2 / (2 * pairs) - margin) / (1 + Z ** 2 / pairs))
    if pairs < MIN_PAIRS:
        reason = "too_few_pairs"
    elif min(positives, pairs - positives) < max(2, pairs / 8):
        # High agreement alone can just mean almost every first result was false.
        reason = "imbalanced_starts"
    elif lower <= 0.5:
        reason = "weak_agreement"
    else:
        reason = "supported"
    # Symmetric Beta(2,2) smoothing. Fall back to no directional evidence.
    repeat = (matches + 2) / (pairs + 4) if reason == "supported" else 0.5
    return dict(pairs=pairs, matches=matches, positive_starts=positives,
                lower=None if lower is None else round(lower, 8),
                reason=reason, repeat=round(repeat, 8))


def assess(rows, target, settings):
    """Look up each side separately. An unseen setting cannot borrow another's history."""
    return [_evidence(rows, target, x) for x in settings]


def forecast(evidence, count):
    """Average one-observation forecasts. Do not multiply dependent repeat scores."""
    no, yes = count
    q = evidence["repeat"]
    return round((yes * q + no * (1 - q)) / (yes + no), 8) if yes + no else 0.5


def example(matches):
    """Build independent simulated pairs with a prescribed number of agreements."""
    if type(matches) is not int or not 0 <= matches <= 32:
        raise ValueError("Supply 0–32 matching pairs")

    def build(key, cache, batch, fast):
        return dict(id=key, conditions=dict(cache=cache, batch=batch), results=dict(fast=fast))

    past = []
    for cache in (True, False):
        for i in range(32):
            outcome = bool(i % 2)
            past.append(build(f"past_{len(past)}", cache, not cache, outcome))
            past.append(build(f"past_{len(past)}", cache, not cache, outcome if i < matches else not outcome))
    rows = [build(f"build_{i}", v, v, v) for i, v in enumerate([False, True] * 8)]
    return [dict(calibration=past), dict(records=rows), dict(records=[build("solo", True, False, True)])]


def demo():
    from .trail import trail

    fixed = (1 - drive.ERROR) ** 2 + drive.ERROR ** 2
    samples = []
    for matches in range(33):
        update = trail(example(matches))
        item, = update["map"]
        observed, = [row for row in item["comparisons"] if row["true"]]
        samples.append(dict(matches=matches, baseline=round(fixed, 8),
                            p_true=observed["p_true"], action=update["action"]))
    return samples
