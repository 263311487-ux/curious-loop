from contextlib import redirect_stdout
from io import StringIO
import json
from unittest import TestCase
from unittest.mock import patch

from tools import evaluate_goals as bench


class GoalsEvaluation(TestCase):
    def test_continuous_signal_and_paired_randomness(self):
        independent, _ = bench.sample(1, "independent")
        steady, (first,) = bench.sample(1, "steady_05")
        switched, (old, new) = bench.sample(1, "switch_05")
        self.assertEqual(old, first)
        self.assertTrue(set(old[:2]).isdisjoint(new[:2]))
        self.assertEqual(steady[:64], switched[:64])
        self.assertEqual([e["id"] for e in switched], [f"e{i}" for i in range(1, 513)])
        hits = [0, 0]
        for i, event in enumerate(switched[1:], 1):
            source, target, direction = old if i < 64 else new
            facts = event["facts"]
            self.assertEqual(set(event), {"id", "facts"})
            self.assertEqual(facts, independent[i]["facts"] | {target: facts[target]})
            hits[i % 2] += (switched[i - 1]["facts"][source] == facts[target]) == (direction == "same")
        self.assertTrue(all(n > 220 for n in hits))

    def test_middle_switch_shares_draws_with_the_two_fixed_regimes(self):
        for seed in range(12):
            steady, _ = bench.sample(seed, "steady_05")
            aligned, labels = bench.sample(seed, "switch_05")
            middle, other = bench.sample(seed, "midstream_05")
            self.assertEqual(labels, other)
            self.assertEqual(steady[:65], middle[:65])
            self.assertEqual(aligned[127:], middle[127:])
            self.assertTrue(any(middle == steady[:i] + aligned[i:] for i in range(65, 128)))

    def test_signed_order_timing_and_silence(self):
        first, second = ("a", "b", "same"), ("c", "d", "opposite")

        def trial(edge=first, at=128, verdict="rejected"):
            def pair(t, label, outcome, score):
                source, target, direction = label
                return [dict(action="ask", at=t, source=source, target=target, direction=direction),
                        dict(action="review", at=t + 64, asked_at=t, verdict=outcome,
                             baseline_brier=0.25, brier=score)]

            return (first, second), pair(64, edge, verdict, 0.50) + pair(at, second, "supported", 0.125)

        rows = [trial(), trial(("b", "a", "same")), trial(("a", "b", "opposite")),
                trial(at=192), trial(verdict="inconclusive"), ((first, second), [])]
        score = bench.summarize(rows)
        self.assertEqual((score["streams"], score["asked_streams"], score["reviews"]), (6, 5, 10))
        self.assertEqual((score["first_hit"], score["first_hit_rejected"]), (3, 2))
        self.assertEqual((score["final_edge_supported"], score["immediate_recovery"]), (5, 1))
        self.assertEqual((score["baseline_brier"], score["brier"]), (0.25, 0.3125))
        labels, updates = trial()
        with self.assertRaisesRegex(ValueError, "review"):
            bench.summarize([(labels, updates[:-1])])

    def test_cli_reproduces_the_real_selector_and_scores(self):
        buffer = StringIO()
        with patch("sys.argv", ["bench", "--seeds", "2", "--start-seed", "2"]), redirect_stdout(buffer):
            bench.main()
        report = json.loads(buffer.getvalue())
        self.assertEqual(report, bench.evaluate(2, 2))
        scores = report["scenarios"]
        self.assertEqual(set(scores), set(bench.SCENARIOS))
        for name in ("independent", "persistence", "trend"):
            self.assertEqual(scores[name]["asked_streams"], 0)
            self.assertIsNone(scores[name]["brier"])
        self.assertGreater(scores["calendar"]["supported_streams"], 0)
        self.assertGreater(scores["switch_05"]["immediate_recovery"], 0)
        steady = scores["steady_05"]
        self.assertGreater(steady["final_edge_supported"], 0)
        self.assertLess(steady["brier"], steady["baseline_brier"])
        for args in ((0, 0), (1, -1)):
            with self.assertRaises(ValueError):
                bench.evaluate(*args)
