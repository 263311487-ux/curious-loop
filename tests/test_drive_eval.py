from unittest import TestCase
from unittest.mock import patch

from tools import evaluate_drive as bench


class DriveEvaluation(TestCase):
    def test_held_out_contexts_and_blind_selection(self):
        trial = bench.sample(7)
        seen = set()
        for row in trial.history + trial.pool + trial.holdout:
            key = row["topic"], tuple(sorted(row["context"].items()))
            self.assertNotIn(key, seen)
            seen.add(key)
        self.assertEqual(len(trial.holdout), 36)
        with patch.object(bench.drive, "decide", return_value={"action": "stop"}) as choose:
            result = bench.run(trial, "drive", 7)
        self.assertEqual(result, bench.run(trial, "passive", 7))
        history, candidates = choose.call_args.args
        self.assertEqual(history, trial.history)
        self.assertEqual(candidates, [dict(topic=r["topic"], context=r["context"], cost=bench.COST)
                                      for r in trial.pool])

    def test_budget_and_random_control(self):
        report = bench.evaluate(3)["means"]
        for scenario, means in report.items():
            for policy, row in means.items():
                self.assertAlmostEqual(row["queries"] * bench.COST, row["spent"])
                self.assertLessEqual(row["diagnostic"] + row["noise"], row["queries"])
                self.assertLessEqual(row["queries"], bench.LIMIT)
                if policy != "drive":
                    self.assertEqual(row["queries"], 0 if policy == "passive" else bench.LIMIT)
                if scenario == "noise_only":
                    self.assertEqual(row["queries"], row["noise"])
        self.assertGreater(report["mixed"]["drive"]["diagnostic"], 0)

    def test_paired_replay_compares_each_split_to_its_own_baseline(self):
        report = bench.evaluate_paired(2)
        self.assertEqual(report["split"], dict(history=250, candidates=50, holdout=200))
        self.assertEqual(report["versus_passive"]["passive"], dict(wins=0, ties=2, losses=0))
        self.assertEqual(report["versus_passive"]["entropy"], dict(wins=1, ties=0, losses=1))
        for policy, row in report["means"].items():
            self.assertEqual(set(row), {"brier", "queries", "spent"})
            self.assertAlmostEqual(row["queries"] * bench.COST, row["spent"])
            self.assertEqual(sum(report["versus_passive"][policy].values()), 2)
