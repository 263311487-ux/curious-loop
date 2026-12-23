"""Check hidden-answer isolation and matched test scoring for the discovery study."""

from collections import Counter
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from random import Random
from unittest import TestCase
from unittest.mock import patch

from curious.discover import predict
from tools import evaluate_discover as bench


class DiscoveryEvaluation(TestCase):
    def test_pool_and_untouched_test_rows_have_matched_context_frequencies(self):
        for name in bench.SCENARIOS:
            records, oracle, test, _ = bench.sample(0, name, 0.05)
            train, pool = records[:32], records[32:]
            self.assertEqual((len(train), len(pool), len(test)), (32, 24, 96))
            self.assertEqual(len({r["id"] for r in records + test}), 152)
            self.assertEqual(set(oracle), {(r["id"], k) for r in pool for k in bench.TARGETS})
            self.assertTrue(all(v is None for r in pool for v in r["results"].values()))
            self.assertTrue(all(type(v) is bool for r in train + test for v in r["results"].values()))
            counts = Counter(tuple(r["conditions"].values()) for r in pool)
            self.assertEqual(sorted(counts.values()), [1, 1, 1, 1, 3, 3, 7, 7])
            self.assertEqual(Counter(tuple(r["conditions"].values()) for r in test),
                             {k: 4 * n for k, n in counts.items()})
            initial = Counter(tuple(r["conditions"].values()) for r in train)
            self.assertEqual(len(initial), 8 if name == "familiar" else 4)

    def test_hidden_rule_changes_with_identical_observations_and_paired_noise(self):
        for seed in range(4):
            simple, oracle, test, decoy = bench.sample(seed, "ambiguous", 0)
            hard, other, fresh, _ = bench.sample(seed, "majority", 0)
            flipped, _, noisy, _ = bench.sample(seed, "majority", 1)
            self.assertEqual(simple, hard)
            self.assertNotEqual(oracle, other)
            self.assertTrue(all(oracle[k] == other[k] for k in oracle if k[1] == decoy))
            signal, = set(bench.TARGETS) - {decoy}
            first = hard[0]
            reverse = (sum(first["conditions"].values()) >= 2) != first["results"][signal]
            for row, old, new in zip(fresh, test, noisy, strict=True):
                self.assertEqual(row["conditions"], old["conditions"])
                self.assertEqual(row["results"][decoy], old["results"][decoy])
                self.assertEqual((sum(row["conditions"].values()) >= 2) ^ reverse, row["results"][signal])
                self.assertEqual(new["results"], row["results"] | {signal: not row["results"][signal]})
            self.assertEqual(flipped[32:], hard[32:])

    def test_selected_cells_are_the_only_evidence_the_model_gains(self):
        records, oracle, _, _ = bench.sample(12, "ambiguous", 0)
        original = deepcopy(records)
        for arm in bench.ARMS:
            updated, answers = bench.run(arm, 12, records, oracle)
            self.assertEqual(records, original)
            asked = {(a["id"], a["target"]): a["value"] for a in answers}
            self.assertEqual(len(asked), 0 if arm == "none" else 2)
            self.assertEqual(asked, {key: oracle[key] for key in asked})
            changed = {(r["id"], k): r["results"][k] for r, old in zip(updated, records, strict=True)
                       for k in bench.TARGETS if old["results"][k] != r["results"][k]}
            self.assertEqual(changed, asked)
            # Changing every unqueried value cannot affect earlier selections.
            altered = {k: v if k in asked else not v for k, v in oracle.items()}
            self.assertEqual(bench.run(arm, 12, records, altered), (updated, answers))

    def test_uncertainty_uses_only_remaining_hidden_cells(self):
        records, _, _, _ = bench.sample(3, "ambiguous", 0)
        a, b = [r["id"] for r in records[32:34]]
        records[32]["results"]["y0"] = True
        forecasts = {(r["id"], k): 0.2 for r in records for k in bench.TARGETS}
        forecasts[a, "y0"] = 0.5
        forecasts[b, "y1"] = 0.51
        with patch.object(bench, "_forecasts", return_value=forecasts):
            self.assertEqual(bench.select("uncertainty", records, records, [], Random(13)), (b, "y1"))

    def test_discovery_can_help_hurt_or_stop_under_the_same_budget(self):
        simple, known, hard = [bench.compare(1, s, 0) for s in bench.SCENARIOS]
        self.assertGreater(simple["discover"]["reduction"], 0)
        # A local truth table can now learn the third flag in this case.
        self.assertGreater(hard["discover"]["reduction"], 0)
        noisy = bench.compare(0, "majority", 0.05)
        self.assertLess(noisy["discover"]["reduction"], 0)
        self.assertEqual(known["discover"], known["none"])
        for scores in (simple, known, hard):
            for row in scores.values():
                self.assertAlmostEqual(row["reduction"], scores["none"]["brier"] - row["brier"])
            for name in ("uniform", "uncertainty"):
                self.assertEqual(scores[name]["checks"], 2)

    def test_brier_is_mean_over_both_untouched_results_and_all_runs(self):
        records, oracle, test, _ = bench.sample(4, "ambiguous", 0.05)
        updated, _ = bench.run("discover", 4, records, oracle)
        errors = [(predict(updated, k, r["conditions"]) - y) ** 2
                  for r in test for k, y in r["results"].items()]
        self.assertAlmostEqual(bench.loss(updated, test), sum(errors) / 192)
        rows = [dict(checks=0, decoy_checks=0, brier=0.2, reduction=0),
                dict(checks=2, decoy_checks=1, brier=0.4, reduction=-0.2)]
        self.assertEqual(bench.summarize(rows), dict(mean_brier=0.3, mean_reduction=-0.1,
                         reduction_se=0.1, mean_checks=1, mean_decoy_checks=0.5, silent=1, worse=1))

    def test_seeded_cli_reproduces_both_rates_and_all_policies(self):
        out = StringIO()
        with patch("sys.argv", ["bench", "--seeds", "2", "--start-seed", "6"]), redirect_stdout(out):
            bench.main()
        report = json.loads(out.getvalue())
        self.assertEqual(report, bench.evaluate(2, 6))
        self.assertEqual(set(report["scenarios"]), {"0.05", "0.15"})
        for cells in report["scenarios"].values():
            for scores in cells.values():
                self.assertEqual(set(scores), set(bench.ARMS))
                self.assertEqual(scores["none"]["silent"], 2)
                self.assertEqual(scores["none"]["mean_checks"], 0)
        for args in ((0, 0), (1, -1)):
            with self.assertRaises(ValueError):
                bench.evaluate(*args)
