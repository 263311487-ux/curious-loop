"""Check the shipped browser arithmetic against the packaged CSV and exact fractions."""

import csv
from fractions import Fraction
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest

from curious.demo import replay


PAGE = Path("stones.html").read_text(encoding="utf8")


def percent(rate):
    # Decimal round-half-up. At 54% small stones, PCNL is exactly 78.425%.
    units = int(10000 * rate + Fraction(1, 2))
    return f"{units // 100}.{units % 100:02d}"


class PublicStones(unittest.TestCase):
    def test_rows_match_the_bundled_counts(self):
        rows = json.loads(re.search(r"^const rows=(.*)$", PAGE, re.M)[1])
        with Path("curious/data/stones.csv").open(encoding="utf8") as stream:
            source = csv.reader(stream)
            self.assertEqual(next(source), ["variant", "group", "successes", "trials"])
            self.assertEqual(rows, [[arm, size, int(n), int(d)] for arm, size, n, d in source])

    @unittest.skipUnless(shutil.which("node"), "Node is optional for testing browser arithmetic")
    def test_all_101_slider_positions(self):
        calculator = PAGE.split('<script id="calculator">')[1].split("</script>")[0]
        probe = """
console.log(JSON.stringify(Array.from({length:101},(_,p)=>{
  const rates=arms.map(arm=>arm.mix(p))
  return [...rates.map(gap),gap(difference(...rates))]
})))
"""
        run = subprocess.check_output(["node", "-"], input=calculator + probe, encoding="utf8")
        actual = json.loads(run)
        case, followup = replay("stones", True)
        counts = case["counts"]

        def rate(arm, group):
            row = counts[arm][group]
            return Fraction(row["successes"], row["trials"])

        def weighted(arm, p):
            return p * rate(arm, "Small") + (1 - p) * rate(arm, "Large")

        self.assertEqual(len(actual), 101)
        for i, result in enumerate(actual):
            p = Fraction(i, 100)
            a, b = (weighted(arm, p) for arm in ("Open surgery", "PCNL"))
            with self.subTest(small_stone_share=i):
                self.assertEqual(result, [percent(a), percent(b), percent(a - b)])
                self.assertLessEqual(Fraction(followup["bounds_pp"]["lower"]), 100 * (a - b))
                self.assertGreaterEqual(Fraction(followup["bounds_pp"]["upper"]), 100 * (a - b))
