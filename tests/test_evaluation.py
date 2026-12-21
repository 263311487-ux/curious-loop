"""Keep reporting errors distinct from wrong, missing and unwanted matches."""

from contextlib import redirect_stdout
from io import StringIO
import json
import sys
from unittest import TestCase
from unittest.mock import patch

from tools import evaluate_connections as evaluation


def match(term):
    return [{"question": f"Does “{term}” matter in “a.md” and “b.md”?"}]


class Evaluation(TestCase):
    def test_five_disjoint_outcomes_and_rule_selection(self):
        cases = [{"id": str(i), "target": target, "left": "first body", "right": "second body"}
                 for i, target in enumerate(["Range", "range", "间隔", None, None])]
        pairs = [(match("range"), match("Range")), (match("other"), []),
                 ([], match("间隔")), (match("other"), []), ([], [])]
        with patch.object(evaluation.wander, "across",
                          side_effect=[answer for pair in pairs for answer in pair]) as across:
            report = evaluation.evaluate(cases)
        self.assertEqual([call.kwargs for call in across.call_args_list], [{}, {"focused": True}] * 5)
        for call in across.call_args_list:
            self.assertEqual(call.args, ({"a.md": "first body", "b.md": "second body"},))
        self.assertEqual(report["totals"]["baseline"], {
            "exact": 1, "wrong_term": 1, "missed": 1, "false_positive": 1, "true_negative": 1})
        self.assertEqual(report["totals"]["current"], {
            "exact": 2, "wrong_term": 0, "missed": 1, "false_positive": 0, "true_negative": 2})
        self.assertEqual(report["cases"][2], {"id": "2", "target": "间隔", "baseline": None, "current": "间隔"})
        output = StringIO()
        with redirect_stdout(output):
            evaluation.display(report)
        self.assertIn("Baseline (v0.7)", output.getvalue())
        self.assertIn("间隔", output.getvalue())
        self.assertNotIn("body", output.getvalue() + json.dumps(report))

    def test_final_set_scores_both_screening_modes(self):
        output = StringIO()
        with patch.object(sys, "argv", ["evaluate_connections", "--set", "test", "--loose", "--json"]), \
                redirect_stdout(output):
            evaluation.main()
        totals = json.loads(output.getvalue())["totals"]
        for mode, counts in {"baseline": [6, 6, 0, 7, 5], "current": [5, 1, 6, 0, 12],
                             "loose": [11, 1, 0, 7, 5]}.items():
            self.assertEqual(totals[mode], dict(zip(evaluation.LABELS, counts, strict=True)))

    def test_invalid_question_is_not_scored_as_silence(self):
        with self.assertRaises(ValueError):
            evaluation.first_term([{"question": "No quoted term here"}])
        with self.assertRaises(ValueError):
            evaluation.first_term(match("alpha") + match("beta"))

    def test_json_report_counts_every_pair_once_in_each_mode(self):
        cases = json.loads(evaluation.CASES.read_text(encoding="utf8"))
        output = StringIO()
        with patch.object(sys, "argv", ["evaluate_connections", "--json"]), redirect_stdout(output):
            evaluation.main()
        report = json.loads(output.getvalue())
        self.assertEqual([r["id"] for r in report["cases"]], [c["id"] for c in cases])
        self.assertTrue(all(set(r) == {"id", "target", "baseline", "current"} for r in report["cases"]))
        positives = sum(c["target"] is not None for c in cases)
        for mode in ("baseline", "current"):
            totals = report["totals"][mode]
            self.assertEqual(totals["exact"] + totals["wrong_term"] + totals["missed"], positives)
            self.assertEqual(totals["false_positive"] + totals["true_negative"], len(cases) - positives)
