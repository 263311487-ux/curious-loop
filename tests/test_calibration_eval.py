from collections import Counter
from unittest import TestCase
from unittest.mock import patch

from curious.gap import gap, pair_predictor
from tools import evaluate_calibration as bench


class CalibrationEvaluation(TestCase):
    def test_separate_rows_paired_within_setting(self):
        turns, cases = bench.sample(400, "cache", 0.05)
        rows = bench.calibration(400, "cache", 0)["calibration"]
        self.assertEqual(len(rows), 128)
        self.assertEqual(rows, bench.calibration(400, "cache", 0)["calibration"])
        used = {r["id"] for t in turns for r in t["records"]} | {r["id"] for r in cases}
        self.assertEqual(len({r["id"] for r in rows} - used), 128)
        pairs = Counter()
        for a, b in zip(rows[::2], rows[1::2], strict=True):
            self.assertEqual(a["conditions"], b["conditions"])
            self.assertEqual(a["results"], b["results"])
            pairs[tuple(a["conditions"].values())] += 1
        self.assertEqual(pairs, {(True, False): 32, (False, True): 32})
        self.assertEqual(Counter(tuple(r["conditions"].values()) for r in cases),
                         {(True, False): 16, (False, True): 16})

    def test_holdouts_hidden_and_silence_does_not_filter_scores(self):
        turns, cases = bench.sample(400, "cache", 0)
        past = bench.calibration(400, "cache", 0.50)
        # Deliberately reverse the returned comparison order.
        comparisons = [dict(conditions=bench.SECOND, p_true=0.25),
                       dict(conditions=bench.FIRST, p_true=0.75)]
        final = dict(action="quiet", map=[dict(target="fast", comparisons=comparisons)])
        with patch.object(bench, "trail", side_effect=[dict(action="quiet"), final]) as replay:
            result = bench.compare(past, turns, cases)
        self.assertEqual([c.args for c in replay.call_args_list],
                         [([past, *turns[:-1]],), ([past, *turns],)])
        self.assertFalse(result["follow"])
        self.assertFalse(result["review"])
        self.assertEqual(result["neutral_brier"], 0.25)
        self.assertAlmostEqual(result["fixed_brier"], 0.095 ** 2)
        self.assertAlmostEqual(result["calibrated_brier"], 0.25 ** 2)

    def test_fixed_reference_matches_original_predictor_and_holdout_changes_only_score(self):
        for rule in bench.RULES:
            turns, cases = bench.sample(413, rule, 0.20)
            past = bench.calibration(413, rule, 0.05)
            result = bench.compare(past, turns, cases)
            rows = {r["id"]: r for t in turns for r in t["records"]}
            predict = pair_predictor(list(rows.values()), gap(turns[0]["records"]))
            score = sum((predict(r["conditions"]) - r["results"]["fast"]) ** 2 for r in cases)
            self.assertAlmostEqual(result["fixed_brier"], score / len(cases))
            changed = [dict(r, results=dict(fast=not r["results"]["fast"])) for r in cases]
            other = bench.compare(past, turns, changed)
            for key in ("follow", "review", "neutral_brier"):
                self.assertEqual(result[key], other[key])

    def test_standard_error_uses_paired_trial_differences(self):
        first = dict(follow=True, review=False, neutral_brier=0.25, fixed_brier=0.1, calibrated_brier=0.2)
        second = dict(first, fixed_brier=0.5, calibrated_brier=0.2)
        self.assertIsNone(bench.summarize([first])["paired_se"])
        summary = bench.summarize([first, second])
        self.assertAlmostEqual(summary["calibrated_minus_fixed"], -0.1)
        self.assertAlmostEqual(summary["paired_se"], 0.2)

    def test_mismatches_use_the_same_test_cases_and_fixed_reference(self):
        report = bench.evaluate(seeds=2)
        self.assertEqual(report["start_seed"], 400)
        self.assertEqual(report["holdouts_per_trial"], 32)
        observed = {}
        for row in report["scenarios"]:
            pair = row["calibration_noise"], row["test_noise"]
            overall = row["overall"]
            observed[pair] = overall
            self.assertEqual(overall["trials"], 8)
            self.assertEqual(overall["neutral_brier"], 0.25)
            self.assertEqual(set(row["by_rule"]), set(bench.RULES))
            for key in ("follow_rate", "review_rate", "fixed_brier", "calibrated_brier"):
                self.assertTrue(0 <= overall[key] <= 1)
                self.assertAlmostEqual(overall[key], sum(s[key] for s in row["by_rule"].values()) / 4)
        self.assertEqual(set(observed), {(0.05, 0.05), (0.20, 0.20), (0.50, 0.50),
                                         (0.05, 0.20), (0.20, 0.05)})
        for (train, test), data in observed.items():
            self.assertEqual(data["fixed_brier"], observed[test, test]["fixed_brier"])
        with self.assertRaises(ValueError):
            bench.evaluate(seeds=0)
        with self.assertRaises(ValueError):
            bench.evaluate(start_seed=-1)
