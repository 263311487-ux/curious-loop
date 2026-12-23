"""Let the agent choose two actual Python number checks. No files or services."""

import json
import re

from curious.discover import explore as run_checks, predict_many


def parses(text):
    try:
        int(text)
    except ValueError:
        return False
    return True


CHECKS = {
    "ascii_match": lambda text: re.fullmatch(r"\d+", text, re.ASCII) is not None,
    "parses": parses,
}


def case(i):
    """Cross the two flags only on unseen inputs."""
    ascii_digits = i % 2 == 0
    underscore = not ascii_digits if i < 24 else ascii_digits
    text = str(10000 + i)
    if underscore:
        text = text[:-3] + "_" + text[-3:]
    if not ascii_digits:
        text = text.translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
    row = dict(id=f"number_{i}", conditions=dict(ascii_digits=ascii_digits, underscore=underscore),
               results=dict.fromkeys(CHECKS))
    return text, row


def prepare():
    records, pool = [], {}
    for i in range(40):
        text, row = case(i)
        if i < 24:
            row["results"] = {name: check(text) for name, check in CHECKS.items()}
        else:
            pool[row["id"]] = text
        records.append(row)
    return records, pool


def explore(records, check):
    """This host authorizes at most two single-cell calls on its private pool."""
    return run_checks(records, check, budget=2)


def run():
    records, pool = prepare()
    result = explore(records, lambda key, target: CHECKS[target](pool[key]))
    updated = [row | dict(results=row["results"].copy()) for row in records]
    by_id = {row["id"]: row["results"] for row in updated}
    for answer in result["trace"]:
        by_id[answer["id"]][answer["target"]] = answer["value"]

    # Score both forecasts on the same fresh strings, never used for selection.
    test = [case(i) for i in range(40, 56)]
    contexts = [row["conditions"] for text, row in test]
    scores = {}
    for name, evidence in (("before", records), ("after", updated)):
        errors = []
        for target, check in CHECKS.items():
            forecasts = predict_many(evidence, target, contexts)
            errors.extend((p - check(text)) ** 2 for p, (text, _) in zip(forecasts, test, strict=True))
        scores[name] = sum(errors) / len(errors)
    for answer in result["trace"]:
        answer["input"] = pool[answer["id"]]
    return dict(trace=result["trace"], stop=result["reason"], test_strings=len(test), brier=scores)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, ensure_ascii=False))
