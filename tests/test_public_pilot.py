"""Keep the public browser replay and the local experiment in sync."""
import csv
import json
from pathlib import Path
import re
import unittest


class PilotPage(unittest.TestCase):
    def test_example_values_match_public_replay(self):
        page = Path("pilot.html").read_text(encoding="utf8")
        rows = json.loads(re.search(r"^const rows=(.*)$", page, re.M)[1])
        with Path("examples/pilot.csv").open(encoding="utf8") as stream:
            source = csv.reader(stream)
            self.assertEqual(next(source), ["group", "first_text_s", "close_s", "corrections"])
            self.assertEqual(rows, [[group, *map(int, values)] for group, *values in source])
        self.assertEqual(len(rows), 8)
        self.assertEqual(sum(row[2] for row in rows if row[0] == "live") / 4
                         - sum(row[2] for row in rows if row[0] == "complete") / 4, 11)
