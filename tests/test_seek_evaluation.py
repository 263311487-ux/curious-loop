"""Compare each possible first measurement and check what early stopping can hide."""

from contextlib import redirect_stdout
from importlib.resources import files
from io import StringIO
from itertools import product
import json
from unittest import TestCase
from unittest.mock import patch

from curious import seek
from tools import evaluate_seek


class SeekEvaluation(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = evaluate_seek.evaluate()

    def test_exhaustive_paths_and_fixed_column_control(self):
        paths = self.report["paths"]
        metrics = ("first_text_s", "close_s", "corrections")
        self.assertEqual(self.report["first_metric"], metrics[0])
        self.assertEqual(self.report["selected_metric"], "close_s")
        self.assertEqual(self.report["fixed_order"], ["close_s", "corrections"])
        observed = [tuple(row["observed"][m] for m in metrics) for row in paths]
        self.assertCountEqual(observed, product(("lt", "eq", "gt"), repeat=3))
        for row in paths:
            signs = row["observed"]
            self.assertEqual(row["first_column"], [0, 1, 2, 3] if signs["first_text_s"] == "lt" else [])
            self.assertEqual(row["one_check"], {"lt": [0, 1], "eq": [2], "gt": [3]}[signs["close_s"]])
            self.assertEqual(row["fixed_first"], {
                "first_text_s": row["first_column"], "close_s": row["one_check"],
                "corrections": {"lt": [0], "eq": [2], "gt": [1, 3]}[signs["corrections"]],
            })
            expected = ["close_s", "corrections"] if signs["close_s"] == "lt" else ["close_s"]
            self.assertEqual(row["checked"], expected)
            fixed = row["one_check"]
            if len(fixed) > 1:
                fixed = [i for i in fixed if i in row["fixed_first"]["corrections"]]
            self.assertEqual(row["remaining"], fixed)
            self.assertTrue(set(row["full_match"]) <= set(row["remaining"]) <= set(row["one_check"]))

    def test_group_totals_and_limits_of_an_isolated_scenario(self):
        groups = self.report["groups"]
        for group, paths, fixed, selected in (("covered", 4, 16, 6), ("outside", 23, 20, 30), ("all", 27, 36, 36)):
            stats = groups[group]
            self.assertEqual((stats["paths"], stats["first_column_remaining"], stats["one_check_remaining"]),
                             (paths, fixed, selected))
            self.assertEqual(stats["fixed_first_remaining"],
                             {"first_text_s": fixed, "close_s": selected, "corrections": selected})
            self.assertEqual(stats["fixed_order_matches"], paths)
        self.assertEqual(groups["all"]["stopped_after"], {"1": 18, "2": 9, "3": 0})
        self.assertEqual(groups["all"]["isolated"], 24)
        self.assertEqual(groups["covered"]["isolated_but_refuted"], 0)
        self.assertEqual(groups["outside"]["isolated_but_refuted"], 20)
        self.assertEqual(groups["outside"]["contradiction"], 3)
        # The same two checked signs can leave a survivor even when first text is slower.
        for row in self.report["paths"]:
            signs = row["observed"]
            if signs["close_s"] == "lt" and signs["corrections"] == "gt":
                self.assertEqual(row["remaining"], [1])
                self.assertEqual(row["full_match"], [1] if signs["first_text_s"] == "lt" else [])

    def test_audit_agrees_with_full_predictions_on_all_27_paths(self):
        bundle = files("curious").joinpath("data").joinpath("seek.json")
        proposal = json.loads(bundle.read_text(encoding="utf8"))["en"]["proposal"]
        for row in self.report["paths"]:
            with self.subTest(observed=row["observed"]):
                data = evaluate_seek.sample(proposal["left"], proposal["right"], row["observed"])
                result = seek.plan(proposal, data, budget=3, prefer="")
                audited = seek.audit(proposal, data, result)
                metrics = [step["metric"] for step in audited["steps"]]
                self.assertEqual(metrics, [m for m in data.columns if m not in row["checked"]])
                self.assertEqual(audited["remaining"], row["full_match"])

    def test_report_shows_all_first_choices_and_the_fixed_order_result(self):
        output = StringIO()
        with patch("sys.argv", ["evaluate_seek"]), redirect_stdout(output):
            evaluate_seek.main()
        lines = [" ".join(line.split()) for line in output.getvalue().splitlines()]
        self.assertIn("group paths first_text_s close_s corrections selected", lines)
        self.assertIn("all 27 36 36 36 36", lines)
        self.assertIn("covered 4 16 6 6 6", lines)
        self.assertIn("outside 23 20 30 30 30", lines)
        self.assertIn("close_s then corrections with early stopping", output.getvalue())
        self.assertIn("27/27 paths", output.getvalue())

    def test_json_matches_repeated_run(self):
        output = StringIO()
        with patch("sys.argv", ["evaluate_seek", "--json"]), redirect_stdout(output):
            evaluate_seek.main()
        self.assertEqual(json.loads(output.getvalue()), self.report)
        self.assertIn("synthetic", self.report["scope"])
