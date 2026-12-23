"""Run one real, in-memory CSV check. No model, network, or file access."""

import csv
from io import StringIO

from curious.gap import gap, pair_predictor


def observe(number, conditions):
    """Serialize one distinct value with Python's default Excel CSV dialect."""
    value = f"order_{number}"
    if conditions["comma"]:
        value += ",new"
    if conditions["quote"]:
        value += '"'
    buffer = StringIO(newline="")
    csv.writer(buffer).writerow([value])
    encoded = buffer.getvalue()
    return dict(id=f"case_{number}", conditions=conditions,
                results=dict(quoted=encoded.startswith('"'), ended_crlf=encoded.endswith("\r\n")))


def run():
    # The first 16 inputs deliberately leave two cases untested.
    records = [observe(i, dict(comma=bool(i % 2), quote=bool(i % 2))) for i in range(16)]
    proposal = gap(records)
    yield proposal
    if proposal["action"] != "propose":
        return
    # This host allows one check on this specific in-memory writer only.
    settings = proposal["conditions"]
    if set(settings) != {"comma", "quote"} or proposal["target"] not in records[0]["results"]:
        raise ValueError("Unexpected CSV experiment")
    result = observe(16, settings)
    other = proposal["sensitivity"]["conditions"]
    predict = pair_predictor(records + [result], proposal)
    yield dict(observed=result, still_untested=other, p_true=predict(other))


if __name__ == "__main__":
    import json

    for update in run():
        print(json.dumps(update, indent=2), flush=True)
