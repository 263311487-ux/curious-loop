from collections import Counter
from unittest import TestCase
from unittest.mock import patch

from tools import evaluate_trail as bench


class TrailEvaluation(TestCase):
    def test_shared_clean_history_balanced_holdout_and_independent_ids(self):
        history = bench.sample(0, "cache", 0.05)[0][:2]
        initial = history[0]["records"]
        self.assertEqual([r["conditions"] for r in initial],
                         [dict(cache=v, batch=v) for v in [False, True] * 8])
        self.assertEqual([r["results"]["fast"] for r in initial], [False, True] * 8)
        for rule, labels in (("cache", (True, False)), ("batch", (False, True)),
                             ("either", (True, True)), ("both", (False, False))):
            turns, cases = bench.sample(7, rule, 0)
            self.assertEqual(turns[:2], history)
            self.assertEqual(history[1]["records"][0], history[0]["records"][-1])
            self.assertEqual([t["records"][0]["results"]["fast"] for t in turns[2:]], list(labels))
            rows = [r for t in turns for r in t["records"]]
            self.assertEqual(len({r["id"] for r in rows + cases}), 19 + bench.TEST_CASES)
            counts = Counter((r["conditions"]["cache"], r["conditions"]["batch"]) for r in cases)
            self.assertEqual(counts, {(True, False): bench.TEST_CASES // 2,
                                      (False, True): bench.TEST_CASES // 2})
            self.assertEqual([r["results"]["fast"] for r in cases], list(labels) * (bench.TEST_CASES // 2))
            noisy, tests = bench.sample(7, rule, 1)
            self.assertEqual(noisy[:2], history)
            for clean, flipped in zip(rows[18:] + cases, [t["records"][0] for t in noisy[2:]] + tests,
                                      strict=True):
                self.assertNotEqual(clean["results"], flipped["results"])

    def test_prefixes_only_and_same_frozen_predictor_even_when_trail_is_silent(self):
        turns, cases = bench.sample(5, "cache", 0)
        with patch("curious.trail.trail", return_value=dict(action="quiet")) as replay, \
                patch.object(bench, "gap", wraps=bench.gap) as rerun, \
                patch.object(bench, "pair_predictor", wraps=bench.pair_predictor) as fit:
            result = bench.compare(turns, cases, "cache")
        self.assertEqual([c.args[0] for c in replay.call_args_list], [turns[:i] for i in range(1, 5)])
        prefixes = [c.args[0] for c in rerun.call_args_list]
        self.assertEqual([len(p) for p in prefixes], [16, 17, 18, 19])
        self.assertEqual([c.args[0] for c in fit.call_args_list], prefixes[2:])
        self.assertIs(fit.call_args_list[0].args[1], fit.call_args_list[1].args[1])
        self.assertEqual(fit.call_args.args[1], bench.gap(prefixes[0]))
        self.assertFalse(result["trail_follow"])
        self.assertFalse(result["leader_hits"])
        self.assertAlmostEqual(result["one_brier"], (0.095 ** 2 + 0.25) / 2)
        self.assertAlmostEqual(result["two_brier"], 0.095 ** 2)

    def test_a_bad_second_result_can_increase_loss_and_mislead_review(self):
        turns, cases = bench.sample(3, "cache", 0)
        turns[-1]["records"][0]["results"]["fast"] = True
        result = bench.compare(turns, cases, "cache")
        self.assertTrue(result["reviews"])
        self.assertFalse(result["leader_hits"])
        self.assertGreater(result["two_brier"], result["one_brier"])

    def test_replay_counts_and_scoring_use_all_seeds(self):
        report = bench.evaluate(seeds=2, start_seed=10)
        self.assertEqual(report, bench.evaluate(seeds=2, start_seed=10))
        for rate in ("5%", "20%"):
            overall = report[rate]["overall"]
            per_rule = report[rate]["by_rule"]
            self.assertEqual(set(per_rule), set(bench.RULES))
            self.assertEqual(overall["trials"], 8)
            for key in ("trail_ask", "trail_quiet", "trail_follow", "gap_repeat", "reviews"):
                self.assertEqual(overall[key], 8)
            self.assertEqual(overall["trail_follow_rate"], 1)
            self.assertEqual(overall["gap_follow_rate"], 0)
            self.assertEqual(overall["leader_hits"], sum(r["leader_hits"] for r in per_rule.values()))
            for key in ("one_brier", "two_brier"):
                self.assertAlmostEqual(overall[key], sum(r[key] for r in per_rule.values()) / 4)
        with self.assertRaises(ValueError):
            bench.evaluate(seeds=0)
        with self.assertRaises(ValueError):
            bench.evaluate(start_seed=-1)
