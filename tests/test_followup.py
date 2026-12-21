"""A second experiment should use the evidence, not the order or prose of a receipt."""

from copy import deepcopy
from fractions import Fraction
from unittest import TestCase

from curious.engine import select
from curious.experiment import discover
from curious.followup import investigate


def example():
    csv = ("variant,group,successes,trials\nAtlas,Easy,81,90\nAtlas,Hard,2,10\n"
           "Birch,Easy,10,10\nBirch,Hard,27,90\n")
    return select(discover(csv, "demo.csv"), 1)[0]


class TestFollowup(TestCase):
    def test_constant_lead_and_stop(self):
        parent = example()
        before = deepcopy(parent)
        result = investigate(parent)
        self.assertEqual(parent, before)
        self.assertEqual(result["kind"], "mix-check")
        self.assertEqual(result["status"], "measured")
        self.assertEqual(result["parent"], parent["id"])
        self.assertEqual(result["bounds_pp"], {"lower": "10", "upper": "10"})
        self.assertIn("n=10", result["steps"][2]["detail"])
        self.assertIsNone(investigate(result))
        self.assertIsNone(investigate({"kind": "question"}))

    def test_prose_and_dict_order_do_not_affect_calculation(self):
        parent = example()
        expected = investigate(parent)
        parent["counts"] = dict(reversed(list(parent["counts"].items())))
        parent["observation"] = "Another winner"
        self.assertEqual(investigate(parent), expected)

    def test_sharp_bounds_for_three_groups(self):
        csv = ("variant,group,successes,trials\n"
               "A,1,80,100\nB,1,9,10\nA,2,0,3\nB,2,1,3\nA,3,0,10\nB,3,1,100\n")
        result = investigate(select(discover(csv, "example"), 1)[0])
        bounds = result["bounds_pp"]
        self.assertEqual(result["leader"], "B")
        self.assertEqual(bounds, {"lower": "1", "upper": "100/3"})
        # Check a grid of possible workloads independently of the bounds calculation.
        observed = set()
        for easy in range(11):
            for mid in range(11 - easy):
                hard = 10 - easy - mid
                a = easy * Fraction(80, 100)
                b = easy * Fraction(9, 10) + mid * Fraction(1, 3) + hard * Fraction(1, 100)
                observed.add(10 * (b - a))
        self.assertEqual((min(observed), max(observed)),
                         (Fraction(bounds["lower"]), Fraction(bounds["upper"])))

    def test_reject_malformed_receipts(self):
        for changes in [{"id": "../directory"}, {"status": "open"}, {"counts": None},
                        {"counts": {"a": {}, "b": {}}}, {"source": "a\nb"}]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                investigate({**example(), **changes})
        for value in (True, 10**12, -1, "42", None, 0, 80):
            parent = example()
            parent["counts"]["Atlas"]["Easy"]["trials"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                investigate(parent)

    def test_reject_missing_group_and_non_reversals(self):
        for changes in [{"successes": 9}, {"successes": 1, "trials": 1}]:
            parent = example()
            parent["counts"]["Birch"]["Easy"].update(changes)
            if changes.get("trials"):
                parent["counts"]["Atlas"]["Easy"]["successes"] = 1
            with self.assertRaises(ValueError):
                investigate(parent)
        parent = example()
        groups = parent["counts"]["Atlas"]
        groups["Other"] = groups.pop("Easy")
        with self.assertRaises(ValueError):
            investigate(parent)
