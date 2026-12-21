"""Check the published counts, both steps and the limits reported to readers."""

from fractions import Fraction
import json
from unittest import TestCase

from curious import engine
from test_cli import call


class StonesDemo(TestCase):
    def invoke(self, *flags):
        code, out, err = call("demo", "--case", "stones", *flags)
        self.assertEqual(code, 0, err)
        return out

    def test_table_2_counts_and_pooled_totals(self):
        row, = json.loads(self.invoke("--json"))
        self.assertEqual(row["source"], "curious/data/stones.csv")
        self.assertEqual(row["kind"], "reversal")
        self.assertEqual(row["counts"], {
            "Open surgery": {"Small": {"successes": 81, "trials": 87},
                             "Large": {"successes": 192, "trials": 263}},
            "PCNL": {"Small": {"successes": 234, "trials": 270},
                     "Large": {"successes": 55, "trials": 80}},
        })
        text = self.invoke()
        for term in ("273/350", "289/350", "87/350", "270/350", "78%", "82.57%",
                     "83.05%", "77.71%", "700 of 1,052", "three months", "2 mm",
                     "10.1186/s12982-019-0087-0", "10.1136/bmj.292.6524.879",
                     "no causal conclusion", "medical advice"):
            self.assertIn(term, text)
        self.assertNotIn("STOP", text)

    def test_linked_receipts_preserve_exact_bounds(self):
        parent, check = json.loads(self.invoke("--loop", "--json"))
        self.assertEqual(parent, json.loads(self.invoke("--json"))[0])
        self.assertEqual(check["parent"], parent["id"])
        self.assertEqual(check["leader"], "Open surgery")
        for row in (parent, check):
            key = row.pop("id")
            self.assertEqual(key, engine.identify(row))
        large = 100 * (Fraction(192, 263) - Fraction(55, 80))
        small = 100 * (Fraction(81, 87) - Fraction(234, 270))
        self.assertEqual(check["bounds_pp"], {"lower": str(large), "upper": str(small)})
        text = self.invoke("--loop")
        self.assertIn("4.25 to 6.44 percentage points", text)
        self.assertIn("STOP", text)
        self.assertNotIn("workload", text)
        self.assertNotIn("tasks", text)

    def test_default_is_still_synthetic(self):
        for flags in ((), ("--loop", "--json")):
            self.assertEqual(call("demo", *flags), call("demo", "--case", "synthetic", *flags))
