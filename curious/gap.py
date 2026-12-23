"""Generate a missing comparison from verified history. Pure, bounded, no I/O."""

import json

from . import drive, learning
from .inquiry import _unique
from .notice import _fisher

MIN_ROWS = 16
MIN_SIDE = 4
MIN_WEIGHT = 0.10
MIN_ACCURACY = 0.85
MIN_BITS = 0.04


def _validate(records):
    if not isinstance(records, list) or len(records) > 512:
        raise ValueError("Supply an array of up to 512 records")
    seen = set()
    schema = {}
    for r in records:
        if not isinstance(r, dict) or set(r) != {"id", "conditions", "results"}:
            raise ValueError("Each record needs exactly id, conditions and results")
        if drive._name(r["id"]) in seen:
            raise ValueError("Supply a unique ID for each observation")
        seen.add(r["id"])
        for group in ("conditions", "results"):
            flags = r[group]
            if not isinstance(flags, dict) or not 1 <= len(flags) <= 8:
                raise ValueError(f"Use 1–8 boolean flags for {group}")
            for name, value in flags.items():
                drive._name(name)
                if type(value) is not bool:
                    raise ValueError("Supply true or false for each flag")
            if set(flags) != schema.setdefault(group, set(flags)):
                raise ValueError(f"Keep the same {group} throughout")
        if schema["conditions"] & schema["results"]:
            raise ValueError("Keep condition and result names disjoint")


def _neighbors(records, names, varied):
    """Only change one observed setting. Exclude even old cases outside the fit."""
    def key(r):
        return tuple(r["conditions"][k] for k in names)

    seen = {key(r) for r in records}
    changes = {}
    for original in sorted({key(r) for r in records[-drive.WINDOW:]}):
        for i, name in enumerate(names):
            if name not in varied:
                continue
            fresh = original[:i] + (not original[i],) + original[i + 1:]
            if fresh not in seen:
                changes.setdefault(fresh, []).append((name, original))
    return changes


def _observations(records, target):
    return [dict(topic=target, context=r["conditions"], outcome=r["results"][target])
            for r in records[-drive.WINDOW:]]


def _supported(models, rows, varied, comparisons):
    rules = {}
    yes = sum(r["outcome"] for r in rows)
    for label, mass, name, invert in models:
        if name not in varied or mass < MIN_WEIGHT:
            continue
        hits = sum((r["context"][name] != invert) == r["outcome"] for r in rows)
        if hits < MIN_ACCURACY * len(rows):
            continue
        # Correct for all condition/result pairs, even those screened out above.
        enabled = [r for r in rows if r["context"][name]]
        p = _fisher(len(rows), len(enabled), yes, sum(r["outcome"] for r in enabled))
        if p * comparisons <= 0.05:
            rules[label] = dict(field=name, matches=[hits, len(rows)], adjusted_p=p * comparisons)
    return rules


def _best(records, names, varied, changes, target, *, paired=False):
    rows = _observations(records, target)
    models = drive._fit(rows, names)
    rules = _supported(models, rows, varied, len(names) * len(records[0]["results"]))
    if len(rules) < 2:
        return None
    best = None
    for bits in sorted(changes):
        x = dict(zip(names, bits))
        probability, gain, forecasts = drive._score(models, x)
        if gain < MIN_BITS or best and gain <= best[0]:
            continue
        # Show the strongest opposing pair among historically supported rules.
        eligible = [f for f in forecasts if f[0] in rules]
        if len({f[2] for f in eligible}) < 2:
            continue
        contrast = [f | rules[f["rule"]] for f in drive._contrast(eligible)]
        fields = {r["field"] for r in contrast}
        if paired:
            other = _reverse(x, contrast)
            if any(r["conditions"] == other for r in records):
                continue
        anchor = next(((k, old) for k, old in changes[bits] if k in fields), None)
        if anchor is None:
            continue
        changed, old = anchor
        settings = ", ".join(f"{k}={str(v).lower()}" for k, v in x.items())
        proposal = dict(action="propose", target=target, conditions=x,
                        question=f"Will {target} be true when {settings}?",
                        anchor=dict(zip(names, old)), changed=changed,
                        contrast=contrast, p_true=round(probability, 8), gain_bits=round(gain, 8))
        best = gain, proposal
    return best


def _pair(records, target, contrast):
    """Equal prior on A, B, A AND B, A OR B. A and B may be inverted."""
    if not records or not isinstance(contrast, list) or len(contrast) != 2:
        raise ValueError("Supply records and a two-rule proposal")
    names = set(records[0]["conditions"])
    tests = {}
    for rule in contrast:
        field = rule.get("field") if isinstance(rule, dict) else None
        if (not isinstance(field, str) or field not in names or field in tests
                or rule.get("rule") not in (field, "not " + field)):
            raise ValueError("Expected two distinct conditions and their original rules")
        tests[field] = rule["rule"] != field

    def predictions(x):
        a, b = (x[k] != invert for k, invert in tests.items())
        return a, b, a and b, a or b

    hits = [0] * 4
    for record in records[-drive.WINDOW:]:
        for i, guess in enumerate(predictions(record["conditions"])):
            hits[i] += guess == record["results"][target]
    odds = (1 - drive.ERROR) / drive.ERROR
    weights = [odds ** (n - max(hits)) for n in hits]

    def forecast(conditions):
        if (not isinstance(conditions, dict) or conditions.keys() != names
                or any(type(v) is not bool for v in conditions.values())):
            raise ValueError("Forecast with the same boolean conditions")
        positive = sum(w for w, value in zip(weights, predictions(conditions)) if value)
        return drive.ERROR + (1 - 2 * drive.ERROR) * positive / sum(weights)

    return forecast


def pair_predictor(records, proposal):
    """Fit the four alternatives for a previously chosen pair on verified data."""
    _validate(records)
    if (not records or not isinstance(proposal, dict) or proposal.get("action") != "propose"
            or not isinstance(proposal.get("target"), str) or proposal["target"] not in records[0]["results"]):
        raise ValueError("Use a proposal with a result present in these records")
    return _pair(records, proposal["target"], proposal.get("contrast"))


def _reverse(conditions, contrast):
    other = conditions.copy()
    for rule in contrast:
        k = rule["field"]
        other[k] = not other[k]
    return other


def _sensitivity(records, proposal):
    # Reverse both competing conditions. The proposed case stays hypothetical.
    target, contrast = proposal["target"], proposal["contrast"]
    other = _reverse(proposal["conditions"], contrast)
    # Reserve the same slot even in the control. Evicting one old record
    # in only the two branches could look like learning from the new result.
    base = records[-(drive.WINDOW - 1):]
    result = dict(conditions=other, seen=sum(r["conditions"] == other for r in records),
                  before=round(_pair(base, target, contrast)(other), 8))
    for outcome, key in ((True, "if_true"), (False, "if_false")):
        hypothetical = dict(conditions=proposal["conditions"], results={target: outcome})
        result[key] = round(_pair(base + [hypothetical], target, contrast)(other), 8)
    return result


def _choices(records, targets, *, paired=False):
    """Score requested targets while correcting for the entire original schema."""
    if len(records) < MIN_ROWS:
        return [], "short_history"
    recent = records[-drive.WINDOW:]
    names = sorted(records[0]["conditions"])
    varied = {k for k in names if MIN_SIDE <= sum(r["conditions"][k] for r in recent)
              <= len(recent) - MIN_SIDE}
    if len(varied) < 2:
        return [], "too_few_conditions"
    changes = _neighbors(records, names, varied)
    if not changes:
        return [], "covered"
    choices = []
    for target in targets:
        choice = _best(records, names, varied, changes, target, paired=paired)
        if choice:
            choices.append(choice)
    return choices, "no_contrast" if not choices else None


def gap(records, *, experience=None):
    """Choose one hypothetical setting and one result to check, without executing it."""
    _validate(records)
    targets = sorted(records[0]["results"]) if records else []
    profile = learning.profile(experience, targets) if experience is not None else None
    choices, reason = _choices(records, targets)
    if reason:
        return dict(action="stop", reason=reason)
    scores = [(gain, i) for i, (gain, _) in enumerate(choices)]
    offers = [proposal for _, proposal in choices]
    if profile is None:
        _, index = max(scores, key=lambda item: item[0])
        result = offers[index]
    else:
        selected = learning.choose(scores, [dict(topic=p["target"]) for p in offers], profile)
        if selected is None:
            return dict(action="stop", reason="no_progress", learning=profile)
        result = offers[selected[1]] | dict(learning=profile)
    return result | dict(sensitivity=_sensitivity(records, result))


def request(stream):
    limit = 1024 * 1024
    raw = getattr(stream, "buffer", stream).read(limit + 1)
    if isinstance(raw, str):
        raw = raw.encode("utf8")
    if len(raw) > limit:
        raise ValueError("Limit the input to 1 MiB")
    data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique)
    if (not isinstance(data, dict) or set(data) not in ({"records"}, {"records", "experience"})
            or "experience" in data and data["experience"] is None):
        raise ValueError("Supply only records and optional experience")
    return gap(**data)


def demo():
    """Only after choosing a test, branch on its two possible results."""
    records = [dict(id=f"build_{i}", conditions=dict(cache=v, batch=v), results=dict(fast=v))
               for i, v in enumerate([False, True] * 8)]
    ask = gap(records)
    target = ask["target"]
    observations = _observations(records, target)
    other = {k: not v for k, v in ask["conditions"].items()}
    outcomes = {}
    for label, outcome in (("fast", True), ("slow", False)):
        check = dict(topic=target, context=ask["conditions"], outcome=outcome)
        sample, = learning.forecast_pair(observations, check, {"other": other})
        outcomes[label] = dict(conditions=other, before=round(sample["before"], 8),
                               p_true=round(sample["after"], 8),
                               balanced=ask["sensitivity"]["if_true" if outcome else "if_false"])
    return dict(simulated=True, ask=ask, outcomes=outcomes)
