"""Test question selection on paired synthetic tables and optionally two UCI datasets."""

import argparse
from csv import DictReader
from hashlib import sha256
from io import StringIO
import json
from random import Random
from urllib.request import urlopen

from curious.notice import notice


SEEDS = 200
ROWS = 160
FIELDS = tuple(f"x{i}" for i in range(8))
AGREEMENT = 0.8
VERDICTS = ("repeated", "not_repeated", "insufficient", "distinguished")


def sample(seed, signal, agreement=AGREEMENT):
    """Vary the planted pair across seeds. Match the other columns across controls."""
    rng = Random(seed)
    left, right = rng.sample(FIELDS, 2)
    rows = []
    for _ in range(2 * ROWS):
        row = {key: rng.choice("01") for key in FIELDS}
        agree = rng.random() < agreement
        if signal:
            row[right] = row[left] if agree else str(1 - int(row[left]))
        rows.append(row)
    return rows[:ROWS], rows[ROWS:], (left, right)


def run(rows, holdout):
    """Commit to a question before exposing any holdout rows."""
    decision = notice(rows)
    if decision["action"] == "stop":
        return {"decision": decision}
    review = notice(rows, holdout)
    if (decision["action"] != "ask" or review["action"] != "review"
            or decision["question"] != review["question"]):
        raise ValueError("The holdout must review the original question")
    return {"decision": decision, "review": review}


def evaluate(seeds=SEEDS, agreement=AGREEMENT):
    report = dict(seeds=seeds, rows_per_batch=ROWS, columns=len(FIELDS), agreement=agreement)
    for scenario, signal in (("independent", False), ("planted", True)):
        counts = dict(asked=0, stopped=0, verdicts=dict.fromkeys(VERDICTS, 0))
        if signal:
            counts.update(picked_pair=0, repeated_pair=0)
        for seed in range(seeds):
            rows, holdout, pair = sample(seed, signal, agreement)
            result = run(rows, holdout)
            if "review" not in result:
                counts["stopped"] += 1
                continue
            counts["asked"] += 1
            verdict = result["review"]["verdict"]
            counts["verdicts"][verdict] += 1
            decision = result["decision"]
            if signal and {decision["target"]["field"], decision["groups"][0]["field"]} == set(pair):
                counts["picked_pair"] += 1
                counts["repeated_pair"] += int(verdict == "repeated")
        report[scenario] = counts
    return report


def fetch(url, digest):
    # Each pinned CSV fits in 52 kB. Check the bytes before decoding or parsing.
    with urlopen(url, timeout=30) as response:
        raw = response.read(65536)
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"Unexpected SHA-256 for {url}")
    return list(DictReader(StringIO(raw.decode("utf-8"))))


def public_case(citation, url, digest, targets, split, note, shuffle_seed=None):
    data = fetch(url, digest)
    for row in data:
        for key in targets:
            del row[key]
    if shuffle_seed is not None:
        Random(shuffle_seed).shuffle(data)
    rows, holdout = data[:split], data[split:]
    return dict(citation=citation, license="https://creativecommons.org/licenses/by/4.0/",
                url=url, sha256=digest, excluded=targets, shuffle_seed=shuffle_seed,
                discovery_rows=len(rows), holdout_rows=len(holdout), note=note, **run(rows, holdout))


def evaluate_public():
    return {
        "solar_flare": public_case(
            "Solar Flare (1989). UCI Machine Learning Repository. https://doi.org/10.24432/C5530G",
            "https://archive.ics.uci.edu/static/public/89/data.csv",
            "a653db52e851ede9935cf95ab46d58ffcf5e9e221d861bf51c894ccd27f081ac",
            ["common flares", "moderate flares", "severe flares"], 323,
            "Discover on 1969 observations and review on 1978 observations. The later batch had "
            "more error correction. Associations may reflect how sunspots are classified.",
        ),
        "car_evaluation": public_case(
            "Bohanec, M. (1988). Car Evaluation. UCI Machine Learning Repository. https://doi.org/10.24432/C5JP48",
            "https://archive.ics.uci.edu/static/public/19/data.csv",
            "0023b86e0dd3502aaa0e4a610ef4d8aebbba7ff40f53fa7c2f0543c68bee5114",
            ["class"], 864,
            "Rule-generated full factorial design. The two halves are complementary subsets "
            "of all possible combinations of the six input features.",
            shuffle_seed=0,
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", action="store_true", help="Also fetch two UCI CSVs in memory and verify SHA-256")
    parser.add_argument("--agreement", type=float, choices=(0.55, 0.65, 0.8), default=AGREEMENT,
                        help="Probability that the planted pair agrees")
    parser.add_argument("--json", action="store_true", help="Print compact JSON on one line")
    args = parser.parse_args()
    report = evaluate(agreement=args.agreement)
    if args.public:
        report["public"] = evaluate_public()
    print(json.dumps(report, indent=None if args.json else 2))


if __name__ == "__main__":
    main()
