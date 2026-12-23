"""Choose an unknown cell by the expected forecast improvement on OTHER cases."""

from collections import defaultdict
from itertools import combinations, product
from math import exp, fsum, lgamma, log

from .drive import ERROR, _name
from .trail import LIMIT, read

MIN_KNOWN = 8
MIN_GAIN = 0.05
MAX_CHECKS = 8
_MISSING = object()


def _validate(records):
    if not isinstance(records, list) or len(records) > 512:
        raise ValueError("Supply an array of at most 512 records")
    ids, schema = set(), {}
    for row in records:
        if not isinstance(row, dict) or row.keys() != {"id", "conditions", "results"}:
            raise ValueError("Each record needs exactly id, conditions and results")
        key = _name(row["id"])
        if key in ids:
            raise ValueError("Keep observation IDs unique")
        ids.add(key)
        for group in ("conditions", "results"):
            fields = row[group]
            if not isinstance(fields, dict) or not 1 <= len(fields) <= 8:
                raise ValueError("Use 1–8 fields per group")
            for name, value in fields.items():
                _name(name)
                if type(value) is not bool and not (group == "results" and value is None):
                    raise ValueError("Use boolean flags and null only for hidden results")
            if fields.keys() != schema.setdefault(group, set(fields)):
                raise ValueError("Use the same fields throughout")
        if schema["conditions"] & schema["results"]:
            raise ValueError("Keep conditions and results separate")
    return sorted(schema.get("conditions", ())), sorted(schema.get("results", ()))


def _rules(names):
    """Give each simple rule family unit mass. Skip pairs for a single condition."""
    for i in range(len(names)):
        yield lambda x, i=i: x[i], 1 / (2 * len(names))
        yield lambda x, i=i: not x[i], 1 / (2 * len(names))
    count = len(names) * (len(names) - 1) // 2
    for i, j in combinations(range(len(names)), 2):
        for a, b in product((False, True), repeat=2):
            yield lambda x, i=i, j=j, a=a, b=b: x[i] == a and x[j] == b, 1 / (8 * count)
            yield lambda x, i=i, j=j, a=a, b=b: x[i] == a or x[j] == b, 1 / (8 * count)


def _key(conditions, names):
    return tuple(conditions[k] for k in names)


class _Model:
    def __init__(self, known, names, contexts):
        # The unknown constant rate has a uniform Beta prior. All other
        # hypotheses make independent errors conditional on the same rule.
        n = len(known)
        yes = sum(y for _, y in known)
        rate = (yes + 1) / (n + 2)
        base = lgamma(yes + 1) + lgamma(n - yes + 1) - lgamma(n + 2)
        # Also allow an arbitrary truth table. Each distinct setting has
        # its own fair latent bit, observed through the same error channel.
        counts = defaultdict(lambda: [0, 0])
        for x, y in known:
            counts[x][y] += 1
        table = 0.0
        local = {}
        for x, (no, yes_at_x) in counts.items():
            a = yes_at_x * log(1 - ERROR) + no * log(ERROR)
            b = no * log(1 - ERROR) + yes_at_x * log(ERROR)
            peak = max(a, b)
            normal = peak + log(exp(a - peak) + exp(b - peak))
            table += normal - log(2)
            local[x] = ERROR + (1 - 2 * ERROR) * exp(a - normal)
        rules = list(_rules(names))
        # Split prior mass 50:50 between the local table and all simpler
        # alternatives combined (rate, literals, and pairs if available).
        weights = [base, table + log(3 if len(names) > 1 else 2)]
        for rule, prior in rules:
            hits = sum(rule(x) == y for x, y in known)
            weights.append(log(prior) + hits * log(1 - ERROR) + (n - hits) * log(ERROR))
        peak = max(weights)
        mass = [exp(v - peak) for v in weights]
        total = fsum(mass)
        self.rate_mass, self.table_mass, *self.mass = [w / total for w in mass]
        self.local = local
        self.rate_second = self.rate_mass * rate * (yes + 2) / (n + 3)
        self.mean, self.positive = {}, {}
        for x in contexts:
            active = tuple(i for i, (rule, _) in enumerate(rules) if rule(x))
            self.positive[x] = active
            self.mean[x] = (self.rate_mass * rate + self.table_mass * local.get(x, 0.5)
                            + (1 - self.rate_mass - self.table_mass) * ERROR
                            + (1 - 2 * ERROR) * fsum(self.mass[i] for i in active))

    def reductions(self, keys, counts):
        # For distinct observations X,Y, expected squared-error reduction at Y
        # after revealing X is Cov(X,Y)^2 / Var(X). Include shared rate variance.
        totals = dict.fromkeys(keys, 0.0)
        variance = {x: p * (1 - p) for x, p in self.mean.items()}
        for i, x in enumerate(keys):
            weights = [ERROR * w for w in self.mass]
            for k in self.positive[x]:
                weights[k] = (1 - ERROR) * self.mass[k]
            offset = self.rate_second + ERROR * fsum(weights)
            for y in keys[i:]:
                joint = offset + (1 - 2 * ERROR) * fsum(weights[k] for k in self.positive[y])
                px = self.local.get(x, 0.5)
                # For two distinct observations at the same setting,
                # E[p²] = E[p] - error*(1-error) under a shared noisy bit.
                pair = px - ERROR * (1 - ERROR) if x == y else px * self.local.get(y, 0.5)
                joint += self.table_mass * pair
                square = (joint - self.mean[x] * self.mean[y]) ** 2
                totals[x] += (counts[y] - (x == y)) * square / variance[x]
                if x != y:
                    totals[y] += counts[x] * square / variance[y]
        return totals


def _known(records, names, target):
    return [(_key(r["conditions"], names), r["results"][target])
            for r in records if r["results"][target] is not None]


def predict_many(records, target, contexts):
    """Forecast fresh, unobserved cases without updating the evidence."""
    names, results = _validate(records)
    if _name(target) not in results or not isinstance(contexts, list) or len(contexts) > 512:
        raise ValueError("Supply a known target and up to 512 contexts")
    for x in contexts:
        if (not isinstance(x, dict) or x.keys() != set(names)
                or any(type(v) is not bool for v in x.values())):
            raise ValueError("Use the original boolean conditions")
    keys = [_key(x, names) for x in contexts]
    model = _Model(_known(records, names, target), names, set(keys))
    return [model.mean[x] for x in keys]


def predict(records, target, conditions):
    return predict_many(records, target, [conditions])[0]


def _candidate(records, names, target):
    groups = defaultdict(list)
    for row in records:
        if row["results"][target] is None:
            groups[_key(row["conditions"], names)].append(row["id"])
    known = _known(records, names, target)
    hidden = len(records) - len(known)
    entry = dict(target=target, known=len(known), hidden=hidden)
    if hidden < 2:
        return dict(entry, reason="no_peers")
    if len(known) < MIN_KNOWN:
        return dict(entry, reason="insufficient_evidence")
    model = _Model(known, names, groups)
    gains = model.reductions(sorted(groups), {x: len(ids) for x, ids in groups.items()})
    winner = max(groups, key=lambda x: round(gains[x], 12))
    gain = round(gains[winner], 12)
    return dict(entry, id=groups[winner][0], p_true=round(model.mean[winner], 12),
                gain=gain, reason="eligible" if gain >= MIN_GAIN else "low_gain")


def _answers(answers, budget):
    if type(budget) is not int or not 0 <= budget <= MAX_CHECKS:
        raise ValueError("Budget must be an integer from 0 to 8")
    if not isinstance(answers, list) or len(answers) > budget:
        raise ValueError("Supply an ordered list of answers within budget")
    for a in answers:
        if (not isinstance(a, dict) or a.keys() != {"id", "target", "value"}
                or type(a["value"]) is not bool):
            raise ValueError("Each answer needs exactly id, target and a boolean value")
        _name(a["id"])
        _name(a["target"])


def discover(records, *, budget=1, answers=_MISSING):
    """Replay earlier choices, accepting only the answers actually requested."""
    names, targets = _validate(records)
    answers = [] if answers is _MISSING else answers
    _answers(answers, budget)
    rows = [dict(row, results=row["results"].copy()) for row in records]
    by_id = {row["id"]: row for row in rows}
    trace, choices = [], {}
    for step in range(len(answers) + 1):
        state = dict(remaining=budget - step, trace=trace)
        if step == budget:
            return dict(state, action="stop", reason="budget", profile=[])
        for target in targets:
            if target not in choices:
                choices[target] = _candidate(rows, names, target)
        profile = [choices[t] for t in targets]
        options = [r for r in profile if r["reason"] == "eligible"]
        if not options:
            if step < len(answers):
                raise ValueError("No answer was requested after stopping")
            reasons = {r["reason"] for r in profile}
            reason = next(r for r in ("low_gain", "insufficient_evidence", "no_peers")
                          if r in reasons or r == "no_peers")
            return dict(state, action="stop", reason=reason, profile=profile)
        best = max(options, key=lambda r: r["gain"])
        key, target = best["id"], best["target"]
        action = dict(id=key, target=target, p_true=best["p_true"], gain=best["gain"])
        if step == len(answers):
            return dict(state, **action, action="ask", profile=profile,
                        question=f"Is {target} true for {key}?")
        answer = answers[step]
        if (answer["id"], answer["target"]) != (key, target):
            raise ValueError("Answer only the requested ID and target in order")
        value = answer["value"]
        by_id[key]["results"][target] = value
        trace.append(dict(action, value=value))
        del choices[target]


def explore(records, check, *, budget=1):
    """Run a host-approved callback on selected cells. None means stop immediately."""
    if not callable(check):
        raise ValueError("Provide a trusted local check(id, target) callback")
    _validate(records)
    # Freeze the original observations before yielding control to the host.
    snapshot = [dict(id=r["id"], conditions=r["conditions"].copy(), results=r["results"].copy())
                for r in records]
    answers = []
    while True:
        step = discover(snapshot, budget=budget, answers=answers)
        if step["action"] == "stop":
            return step
        key, target = step["id"], step["target"]
        value = check(key, target)
        if value is None:
            return dict(action="stop", reason="unavailable", remaining=step["remaining"] - 1,
                        trace=step["trace"], profile=[], attempted=dict(id=key, target=target))
        if type(value) is not bool:
            raise ValueError("A check must return a boolean result or None to stop")
        answers.append(dict(id=key, target=target, value=value))


def request(stream):
    data = read(stream)
    if (not isinstance(data, dict) or "records" not in data
            or not data.keys() <= {"records", "answers", "budget"}):
        raise ValueError("Supply records and optional budget and answers")
    return discover(**data)


def simulated():
    """24 labeled jobs followed by 12 with hidden results. No answer key included."""
    records = []
    for i in range(36):
        cache = i % 2 == 0 if i < 24 else i < 32
        batch = cache if i < 24 else not cache
        records.append(dict(id=f"job_{i + 1}", conditions=dict(cache=cache, batch=batch),
                            results=dict(fast=cache if i < 24 else None,
                                         retry=i % 4 < 2 if i < 24 else None)))
    return records


def demo():
    """Only the simulated host sees the outcome until the policy asks for it."""
    records = simulated()
    answers, steps = [], []
    by_id = {row["id"]: row["conditions"] for row in records}
    while True:
        step = discover(records, budget=2, answers=answers)
        steps.append(step)
        if step["action"] == "stop":
            return dict(simulated=True, steps=steps)
        row_id, target = step["id"], step["target"]
        value = by_id[row_id]["cache"] if target == "fast" else int(row_id[4:]) % 4 in (1, 2)
        answers.append(dict(id=row_id, target=target, value=value))
