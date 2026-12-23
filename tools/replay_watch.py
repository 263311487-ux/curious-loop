"""Replay the first 512 days of UCI Bike Sharing in order. Only --public downloads data."""

import argparse
from csv import DictReader
from datetime import date, timedelta
from hashlib import sha256
from io import BytesIO, StringIO
from itertools import combinations
import json
from urllib.request import urlopen
from zipfile import ZipFile

from curious.watch import BLOCK, LIMIT, watch


URL = "https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip"
ZIP_SHA256 = "b70182d0d0508e9abbb79306ce5c0cec34869000f8220175ac83d11dbe845401"
CSV_SHA256 = "a6bcf826782d3c0fbfdcbeead17cd0884185a0dafe8ff10cd48a874ee7ba18be"
FIELDS = {
    "working_day": "workingday == 1",
    "rentals_ge_2000": "cnt >= 2000",
    "temp_ge_half": "temp >= 0.5 (normalized temperature)",
    "casual_ge_quarter": "4 * casual >= cnt",
}
DAYS = 512


def fetch():
    # Verify each bounded byte string before opening the ZIP or parsing the CSV.
    with urlopen(URL, timeout=45) as response:
        raw = response.read(279992 + 1)
    if sha256(raw).hexdigest() != ZIP_SHA256:
        raise ValueError("Unexpected UCI ZIP SHA-256")
    with ZipFile(BytesIO(raw)) as archive:
        csv = archive.read("day.csv")
    if sha256(csv).hexdigest() != CSV_SHA256:
        raise ValueError("Unexpected day.csv SHA-256")
    rows = list(DictReader(StringIO(csv.decode("utf-8"))))
    start = date(2011, 1, 1)
    if len(rows) != 731 or any(row["dteday"] != (start + timedelta(days=i)).isoformat()
                               for i, row in enumerate(rows)):
        raise ValueError("Expected 731 consecutive days in source order from 2011-01-01")
    return rows


def event(row):
    total = int(row["cnt"])
    return dict(id="day_" + row["dteday"].replace("-", ""), facts=dict(
        working_day=row["workingday"] == "1",
        rentals_ge_2000=total >= 2000,
        temp_ge_half=float(row["temp"]) >= 0.5,
        casual_ge_quarter=4 * int(row["casual"]) >= total,
    ))


def evidence(events, rows, start, end, phase):
    """Count days directly, independently of watch's choice of question."""
    facts = [e["facts"] for e in events[start:end]]
    working = [f for f in facts if f["working_day"]]
    other = [f for f in facts if not f["working_day"]]

    def counts(group):
        return dict(days=len(group), rentals_ge_2000=sum(f["rentals_ge_2000"] for f in group))

    return dict(
        phase=phase, first=start + 1, last=end, start=rows[start]["dteday"], end=rows[end - 1]["dteday"],
        days=len(facts), true_days={k: sum(f[k] for f in facts) for k in FIELDS},
        equal_days={f"{a} == {b}": sum(f[a] == f[b] for f in facts) for a, b in combinations(FIELDS, 2)},
        working_day=counts(working), non_working_day=counts(other),
    )


def evaluate_public():
    rows = fetch()
    events = [event(row) for row in rows[:DAYS]]
    result = watch(events)
    actions = {u["at"]: u["action"] for u in result["updates"]}
    # Replay validates the entire input even if its decision was already final.
    # Show only batches used by the policy, including the reserved block only on review.
    stop = max(actions, default=LIMIT - BLOCK)
    if not actions:
        for at in (32, 64):
            if watch(events[:at])["status"] == "quiet":
                stop = at
                break
    batches = [evidence(events, rows, 0, 32, "learn")]
    if stop >= 64:
        batches.append(evidence(events, rows, 32, 64, "reference"))
    for end in range(64 + BLOCK, stop + 1, BLOCK):
        batches.append(evidence(events, rows, end - BLOCK, end, actions.get(end, "monitor")))
    return dict(
        citation="Fanaee-T, H. (2013). Bike Sharing. UCI Machine Learning Repository.",
        doi="https://doi.org/10.24432/C5W894", license="https://creativecommons.org/licenses/by/4.0/",
        url=URL, zip_sha256=ZIP_SHA256, member="day.csv", csv_sha256=CSV_SHA256,
        sequence=dict(source_days=len(rows), supplied_days=len(events), order="consecutive days in file order",
                      start=rows[0]["dteday"], end=rows[DAYS - 1]["dteday"], positions="1-based, inclusive"),
        fields=FIELDS, watch=result, batches=batches,
        note="Exploratory replay with manually chosen thresholds after inspecting the data. "
             "The baseline starts in winter. Seasonal changes and time trends can affect these counts. "
             "A repeated change does not establish its cause.",
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--public", action="store_true", help="Fetch and verify UCI data in memory")
    args = parser.parse_args(argv)
    if not args.public:
        parser.print_help()
        return
    try:
        report = evaluate_public()
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
