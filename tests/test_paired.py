"""Check binary comparisons by task, including changes hidden by the totals."""

from contextlib import redirect_stdout
from io import StringIO
import unittest

from curious import engine, paired
from curious.__main__ import show


HEADER = "task,group,before,after\n"


class PairedTests(unittest.TestCase):
    def test_all_four_outcomes_and_group_totals(self):
        report = paired.analyze(HEADER + "d,z,1,0\nb,a,0,1\na,z,0,0\nc,a,1,1\ne,a,0,1")
        self.assertEqual(report, {
            "total": 5, "before": 2, "after": 3, "both": 1, "neither": 1,
            "gained": 2, "lost": 1, "net": 1,
            "groups": [
                {"group": "a", "total": 3, "before": 1, "after": 3, "both": 1,
                 "neither": 0, "gained": 2, "lost": 0, "net": 2},
                {"group": "z", "total": 2, "before": 1, "after": 0, "both": 0,
                 "neither": 1, "gained": 0, "lost": 1, "net": -1},
            ],
            "changes": [
                {"task": "d", "group": "z", "before": 1, "after": 0},
                {"task": "b", "group": "a", "before": 0, "after": 1},
                {"task": "e", "group": "a", "before": 0, "after": 1},
            ],
        })

    def test_csv_order_unicode_bom_and_blank_lines(self):
        rows = ' "x,🦉,1,0\n\n"  f,""o""  "," 题 ","0","1"\nF,alpha,1,0\n'
        report = paired.analyze("\ufeff\r\n" + (HEADER + rows).replace("\n", "\r\n"))
        self.assertEqual([g["group"] for g in report["groups"]], ["alpha", "题", "🦉"])
        self.assertEqual([c["task"] for c in report["changes"]], ['"x', 'f,"o"', 'F'])

    def test_loss_even_with_equal_or_better_totals(self):
        for extra, net in (("", -1), ("b,y,0,1\n", 0), ("b,y,0,1\nc,x,0,1\n", 1)):
            with self.subTest(net=net):
                report = paired.analyze(HEADER + "a,x,1,0\n" + extra)
                self.assertEqual(report["net"], net)
                finding = paired.finding(report, "example.csv")
                self.assertEqual(finding["kind"], "paired")
                self.assertEqual(finding["status"], "counterexample")
                self.assertEqual(finding["comparison"], report)
                self.assertEqual(finding["source"], "example.csv")

    def test_receipt_names_first_loss_in_group_with_most_losses(self):
        report = paired.analyze(HEADER + "first,a,1,0\nsecond,b,1,0\nthird,b,1,0\nfourth,b,0,1")
        finding = paired.finding(report, "tasks.csv")
        self.assertIn("second", finding["next"])
        self.assertIn("b", finding["next"])
        records = engine.select([finding, finding], 2)
        self.assertEqual(len(records), 1)
        output = StringIO()
        with redirect_stdout(output):
            show(records)
        self.assertIn("[COUNTEREXAMPLE]", output.getvalue())
        self.assertIn("second", output.getvalue())

    def test_unchanged_group_with_most_flips_exposes_a_pair(self):
        # The first group has the most losses but a lower score. Both "a" and
        # "b" change four tasks. Resolve the tie by group, then use CSV order.
        report = paired.analyze(HEADER + (
            "x1,x,1,0\nx2,x,1,0\nx3,x,1,0\nc1,c,0,1\nc2,c,1,0\n"
            "b4,b,0,1\nb3,b,1,0\nb2,b,0,1\nb1,b,1,0\n"
            "a4,a,0,1\na3,a,1,0\na2,a,0,1\na1,a,1,0\na0,a,1,1"
        ))
        finding = paired.finding(report, "cases.csv")
        detail = finding["steps"][-1]["detail"]
        self.assertEqual(detail.count("3/5"), 2)
        for task in ("a3", "a4"):
            self.assertIn(task, detail)
            self.assertIn(task, finding["next"])
        for task in ("x1", "b4", "c1", "a2", "a1"):
            self.assertNotIn(task, detail)
            self.assertNotIn(task, finding["next"])

    def test_no_losses_and_no_prior_successes(self):
        for outcomes in ("1,1", "0,1", "0,0"):
            report = paired.analyze(HEADER + "one,x," + outcomes)
            finding = paired.finding(report, "tasks.csv")
            self.assertEqual(finding["status"], "measured" if report["before"] else "inconclusive")
            if not report["before"]:
                self.assertIn("no prior", finding["evidence"].lower())
        self.assertEqual(report["changes"], [])

    def test_reject_duplicates_across_groups_after_trimming(self):
        for group in ("x", "y"):
            with self.assertRaisesRegex(ValueError, "Duplicate task"):
                paired.analyze(HEADER + f' id,x,1,0\n"id ",{group},0,1')

    def test_reject_malformed_or_ambiguous_data(self):
        for text in (None, b"hello", "", "\n", HEADER, HEADER + "\n\n",
                     "group,task,before,after\ng,t,0,1", " task,group,before,after\nt,g,0,1",
                     "task,group,before,before\nt,g,0,1", "\ufeff\ufeff" + HEADER + "t,g,0,1",
                     HEADER + 't,"oops,1,1', HEADER + '"t"oops,g,1,1',
                     HEADER + 't,"g\ny",1,1', HEADER + "t,z,1", HEADER + "t,z,1,1,",
                     HEADER + " ,g,1,1", HEADER + "t,,1,1", HEADER + "t,\tg,1,0",
                     HEADER + "t\x00,g,1,0", HEADER + "t,g,0,1\n   \n"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                paired.analyze(text)
        for flag in ("", " 1", "0 ", "1.0", "01", "１", "+1", "2", "true", "False"):
            for pair in (f"{flag},1", f"0,{flag}"):
                with self.subTest(pair=pair), self.assertRaises(ValueError):
                    paired.analyze(HEADER + "t,g," + pair)

    def test_size_and_label_limits(self):
        name = "测" * 120
        text = HEADER + f" {name} ,{name},0,0\n"
        padded = text + "\n" * (1_048_576 - len(text.encode()))
        self.assertEqual(paired.analyze(padded)["total"], 1)
        for invalid in ("\ufeff" + padded, HEADER + f"{name}x,g,0,0", HEADER + f"t,{name}x,0,0"):
            with self.assertRaises(ValueError):
                paired.analyze(invalid)

    def test_group_and_row_limits(self):
        rows = HEADER + "".join(f"t{i},g{i % 100},0,1\n" for i in range(10_000))
        report = paired.analyze(rows)
        self.assertEqual(len(report["groups"]), 100)
        self.assertEqual(report["gained"], 10_000)
        with self.assertRaises(ValueError):
            paired.analyze(rows + "last,g0,1,1")
        with self.assertRaises(ValueError):
            paired.analyze(HEADER + "".join(f"t{i},g{i},0,0\n" for i in range(101)))
