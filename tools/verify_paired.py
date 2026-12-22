"""Rebuild the public task pairs from two pinned SWE-bench result files."""

import argparse
from base64 import b64decode
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from urllib.request import Request, urlopen

from curious import paired


REV = "40f164d5b8f1d249bf95a6df8b74b577fd8e519d"
RUN = "20251211_mini-v1.17.2_gpt-5.2-2025-12-11"
DIGESTS = (
    "de4f7398dcc2a4aaa404730eeda29df73a58350d9598475fd51811598e1450e8",
    "e5362fa944a5c52ee3dce7e4f38cf38ba4e797ccbe937d196d7f691a642a7674",
)
CSV = Path(__file__).resolve().parents[1] / "curious" / "data" / "swebench.csv"


def download(run):
    url = ("https://api.github.com/repos/SWE-bench/experiments/contents/"
           f"evaluation/verified/{run}/per_instance_details.json?ref={REV}")
    with urlopen(Request(url, headers={"Accept": "application/vnd.github+json"}), timeout=30) as response:
        return b64decode(json.load(response)["content"])


def unique(items):
    result = dict(items)
    if len(items) != len(result):
        raise ValueError("Duplicate key in source")
    return result


def rebuild(first, second):
    runs = [json.loads(raw, object_pairs_hook=unique) for raw in (first, second)]
    a, b = runs
    if a.keys() != b.keys() or len(a) != 500:
        raise ValueError("Expected the same 500 task IDs in both runs")
    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["task", "group", "before", "after"])
    for task in sorted(a):
        group, _, number = task.rpartition("-")
        flags = [run[task]["resolved"] for run in runs]
        if "__" not in group or not number.isdecimal() or any(type(x) is not bool for x in flags):
            raise ValueError("Expected project IDs and Boolean outcomes")
        writer.writerow([task, group, *map(int, flags)])
    return output.getvalue()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--files", type=Path, nargs=2, metavar=("A", "B"),
                     help="Read the two original JSON files locally instead of downloading them")
    args = cli.parse_args()
    raw = [p.read_bytes() for p in args.files] if args.files else [download(RUN), download(RUN + "-high")]
    if tuple(sha256(x).hexdigest() for x in raw) != DIGESTS:
        cli.error("Input bytes differ from the pinned sources. Check the revision and file order.")
    table = rebuild(*raw)
    if table != CSV.read_text(encoding="utf-8"):
        cli.error("The bundled CSV does not match the two source files")
    result = paired.analyze(table)
    print(f"Verified {result['total']} matched tasks. Both {result['both']}, neither {result['neither']}, "
          f"A only {result['lost']}, B only {result['gained']}, net {result['net']:+d}.")


if __name__ == "__main__":
    main()
