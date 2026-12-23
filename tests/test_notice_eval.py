from contextlib import redirect_stdout
from hashlib import sha256
from io import BytesIO, StringIO
import json
from unittest import TestCase
from unittest.mock import patch

from tools import evaluate_notice as bench


class NoticeEvaluation(TestCase):
    def test_paired_controls_preserve_other_columns_and_signal_in_both_batches(self):
        actual = bench.sample(7, True)
        self.assertEqual(actual, bench.sample(7, True))
        left, right = actual[2]
        for plain, planted in zip(bench.sample(7, False)[:2], actual[:2]):
            self.assertEqual(len(planted), 160)
            self.assertEqual(tuple(planted[0]), tuple(f"x{i}" for i in range(8)))
            for a, b in zip(plain, planted, strict=True):
                self.assertEqual(a | {right: b[right]}, b)
            self.assertAlmostEqual(sum(r[left] == r[right] for r in planted) / 160, 0.8, delta=0.1)
            self.assertAlmostEqual(sum(r[left] == r[right] for r in plain) / 160, 0.5, delta=0.15)

    def test_question_commitment_and_counts(self):
        first, second = (bench.sample(seed, True)[2] for seed in range(2))
        other = next(field for field in bench.FIELDS if field not in second)
        responses = [{"action": "stop", "reason": "weak"}] * 2
        for (left, right), verdict in ((first, "repeated"), ((second[0], other), "not_repeated")):
            question = f"Does {left} track {right}?"
            responses.extend([dict(action="ask", question=question, target=dict(field=left), groups=[dict(field=right)]),
                              dict(action="review", question=question, verdict=verdict)])
        with patch.object(bench, "notice", side_effect=responses) as decide:
            report = bench.evaluate(2)
        self.assertEqual([len(call.args) for call in decide.call_args_list], [1, 1, 1, 2, 1, 2])
        self.assertEqual(report["independent"]["stopped"], 2)
        self.assertEqual(report["planted"]["asked"], 2)
        self.assertEqual(report["planted"]["picked_pair"], 1)
        self.assertEqual(report["planted"]["repeated_pair"], 1)
        self.assertEqual(report["planted"]["verdicts"],
                         dict(repeated=1, not_repeated=1, insufficient=0, distinguished=0))

    def test_rejects_switching_questions_after_seeing_holdout(self):
        with patch.object(bench, "notice", side_effect=[dict(action="ask", question="A?"),
                                                      dict(action="review", question="B?")]):
            with self.assertRaisesRegex(ValueError, "original question"):
                bench.run([], [])

    def test_planted_signal_with_real_selector(self):
        report = bench.evaluate(3, agreement=0.8)
        self.assertEqual(report["planted"]["repeated_pair"], 3)
        self.assertEqual(report["independent"]["verdicts"]["repeated"], 0)

    def test_download_requires_opt_in_and_exact_digest(self):
        out = StringIO()
        with patch.object(bench, "urlopen") as download, patch.object(bench, "evaluate", return_value={}):
            with patch("sys.argv", ["evaluate_notice", "--json"]), redirect_stdout(out):
                bench.main()
            self.assertEqual(json.loads(out.getvalue()), {})
            download.assert_not_called()
            download.return_value = BytesIO(b"changed")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                bench.evaluate_public()

    def test_public_case_excludes_targets_before_chronological_split(self):
        raw = b"spot size,activity,count\nS,1,0\nR,2,1\nX,2,0\n"
        with patch.object(bench, "urlopen", return_value=BytesIO(raw)), patch.object(bench, "run", return_value={}) as run:
            report = bench.public_case("sample", "https://example.org", sha256(raw).hexdigest(), ["count"], 1, "")
        self.assertEqual(report["holdout_rows"], 2)
        run.assert_called_once_with([{"spot size": "S", "activity": "1"}],
                                    [{"spot size": "R", "activity": "2"}, {"spot size": "X", "activity": "2"}])
