from collections import Counter
from unittest import TestCase
from unittest.mock import patch

from tools import evaluate_gap as bench


class GapEvaluation(TestCase):
    def test_matched_worlds_and_independent_case_ids(self):
        single, both, either, noise = (bench.sample(7, s) for s in bench.SCENARIOS)
        self.assertEqual(single, bench.sample(7, "single"))
        self.assertEqual(single.records, both.records)
        self.assertEqual(single.records, either.records)
        self.assertEqual(single.pair, both.pair)
        self.assertEqual(single.target, both.target)
        self.assertNotEqual(single.answers, both.answers)
        self.assertNotEqual(single.answers, either.answers)
        self.assertIsNone(noise.target)
        a, b = single.pair

        def counts(rows):
            return Counter((r["conditions"][a], r["conditions"][b]) for r in rows)

        self.assertEqual(counts(single.records), {(False, False): 16, (True, True): 16})
        self.assertEqual(counts(single.holdout), {(u, v): 4 for u in (False, True) for v in (False, True)})
        seen = {tuple(r["conditions"][k] for k in bench.FIELDS) for r in single.records}
        self.assertEqual(len(seen), 32)
        self.assertEqual(set(single.answers), set(bench.SPACE) - seen)
        all_rows = single.records + list(single.answers.values()) + single.holdout
        self.assertEqual(len({row["id"] for row in all_rows}), len(all_rows))
        for bits, answer in single.answers.items():
            x = answer["conditions"]
            if not x[a] or x[b]:
                self.assertEqual(answer, both.answers[bits])
            if x[a] or not x[b]:
                self.assertEqual(answer, either.answers[bits])

    def test_selector_sees_only_the_past_and_abstention_matches_passive(self):
        trial = bench.sample(5, "single")
        with patch("curious.gap.gap", return_value=dict(action="stop", reason="quiet")) as gap:
            result = bench.run(trial, "gap", 5)
            gap.assert_called_once_with(trial.records)
        self.assertEqual(result, bench.run(trial, "passive", 5))
        with patch.object(bench, "choose", return_value=(trial.target, trial.records[0]["conditions"])):
            with self.assertRaisesRegex(ValueError, "unseen"):
                bench.run(trial, "gap", 5)

    def test_both_active_policies_receive_exactly_one_row_for_all_results(self):
        trial = bench.sample(2, "and")
        a, b = trial.pair
        example = next(r for r in trial.answers.values() if r["conditions"][a] != r["conditions"][b])
        for policy in ("gap", "random"):
            with patch.object(bench, "choose", return_value=(trial.target, example["conditions"])), \
                    patch.object(bench.drive, "predict", return_value=0.5) as predictor:
                score = bench.run(trial, policy, 2)
            self.assertEqual(score["hit"], 1)
            self.assertEqual(score["brier"], 0.25)
            self.assertEqual(predictor.call_count, 16 * len(bench.RESULTS))
            for call in predictor.call_args_list:
                history, topic, _ = call.args
                self.assertEqual(len(history), 33)
                self.assertEqual(history[-1], dict(topic=topic, context=example["conditions"],
                                                  outcome=example["results"][topic]))

    def test_scoring_counts_questions_and_misses_per_trial(self):
        report = bench.evaluate(seeds=3)
        for scenario in bench.SCENARIOS:
            r = report[scenario]
            self.assertEqual(r["passive"]["asked"], 0)
            self.assertEqual(r["random"]["asked"], 3)
            for policy in bench.POLICIES:
                data = r[policy]
                four = report["four_rules"][scenario][policy]
                self.assertEqual(four["asked"], data["asked"])
                self.assertTrue(0 <= four["brier"] <= 1)
                self.assertEqual(data["ask_rate"], data["asked"] / 3)
                self.assertTrue(0 <= data["brier"] <= 1)
                if scenario == "noise":
                    self.assertNotIn("hit", data)
                    continue
                self.assertEqual(data["hit"] + data["missed"], 3)
                self.assertTrue(0 <= four["conflict_brier"] <= 1)
                self.assertEqual(four["hit"], data["hit"])
                self.assertLessEqual(data["hit"], min(data["right_target"], data["split_pair"]))
                self.assertEqual(sum(data["conflict_vs_passive"].values()), 3)
        for k in ("asked", "right_target", "split_pair", "hit"):
            self.assertEqual(report["single"]["gap"][k], report["and"]["gap"][k])
            self.assertEqual(report["single"]["gap"][k], report["or"]["gap"][k])

    def test_prediction_pair_is_frozen_once_and_never_uses_the_planted_target(self):
        trial = bench.sample(2, "or")
        other = next(k for k in bench.RESULTS if k != trial.target)
        checked = next(iter(trial.answers.values()))
        proposal = dict(action="propose", target=other, conditions=checked["conditions"])
        with patch("curious.gap.gap", return_value=proposal) as select, \
                patch("curious.gap.pair_predictor", return_value=lambda x: 0.0) as fit, \
                patch.object(bench.drive, "predict", return_value=0.5):
            base, four = bench.compare(trial, 2)
        select.assert_called_once_with(trial.records)
        self.assertEqual(fit.call_count, 3)
        for policy, call in zip(bench.POLICIES, fit.call_args_list, strict=True):
            rows, rule = call.args
            self.assertIs(rule, proposal)
            self.assertEqual(rows[:32], trial.records)
            self.assertEqual(len(rows), 32 if policy == "passive" else 33)
            if policy == "gap":
                self.assertEqual(rows[-1], checked)
            self.assertEqual(base[policy]["brier"], 0.25)
            self.assertEqual(four[policy]["target_brier"], 0.25)
            expected = (32 * 0.25 + sum(r["results"][other] for r in trial.holdout)) / 48
            self.assertAlmostEqual(four[policy]["brier"], expected)

    def test_start_seed_and_no_proposal_fallback(self):
        with patch("curious.gap.gap", return_value=dict(action="stop")), \
                patch("curious.gap.pair_predictor") as fit, \
                patch.object(bench, "sample", wraps=bench.sample) as sample:
            report = bench.evaluate(seeds=2, start_seed=1000)
        self.assertEqual([c.args[0] for c in sample.call_args_list], [1000, 1001] * len(bench.SCENARIOS))
        fit.assert_not_called()
        for scenario in bench.SCENARIOS:
            self.assertEqual(report[scenario], report["four_rules"][scenario])
        with self.assertRaises(ValueError):
            bench.evaluate(start_seed=-1)
