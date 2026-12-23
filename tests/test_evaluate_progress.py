"""Protect the boundaries, paired controls and denominators of the progress study."""

from contextlib import redirect_stdout
from io import StringIO
import json
from unittest import TestCase
from unittest.mock import patch

from curious.goals import goals
from tools import evaluate_progress as bench


class ProgressEvaluation(TestCase):
    def test_change_only_the_initial_history_or_only_the_unseen_outcomes(self):
        for seed in range(8):
            stable, familiar, _ = bench.sample(seed, "stable")
            events, first, new = bench.sample(seed, "emerging_05")
            reversal, _, _ = bench.sample(seed, "reversal")
            relearn, known, again = bench.sample(seed, "relearn")
            self.assertEqual(again, new)
            self.assertEqual(known[1][:2], new[:2])
            self.assertNotEqual(known[1][2], new[2])
            self.assertEqual(relearn[64:], events[64:])
            self.assertTrue(all(a["facts"][new[1]] != b["facts"][new[1]]
                                for a, b in zip(relearn[1:64], stable[1:64])))
            self.assertEqual(familiar, (*first, new))
            self.assertEqual(len(events), 256)
            self.assertEqual(len(set(first[0][:2] + new[:2])), 4)
            self.assertEqual(stable[64:], events[64:])
            self.assertNotEqual(stable[:64], events[:64])
            self.assertEqual(reversal[:192], events[:192])
            for i, e in enumerate(events):
                self.assertEqual(set(e), {"id", "facts"})
                self.assertEqual(set(e["facts"]), set(bench.FIELDS))
                if i >= 192:
                    y = new[1]
                    self.assertEqual(reversal[i]["facts"], e["facts"] | {y: not e["facts"][y]})
                if i:
                    a, b, direction = first[0]
                    self.assertEqual(events[i - 1]["facts"][a] == e["facts"][b], direction == "same")

    def test_snapshot_matches_a_fresh_goals_session_on_the_last_two_batches(self):
        for scenario in bench.SCENARIOS:
            events, familiar, new = bench.sample(6, scenario)
            results, _ = bench.trial(events, familiar, new)
            snapshot = results["snapshot"]
            updates = goals(events[128:])["updates"]
            if not updates or updates[0]["at"] != 64:
                self.assertIsNone(snapshot)
                continue
            review = updates[1]
            self.assertEqual(bench.edge(snapshot), bench.edge(review))
            self.assertEqual(snapshot["verdict"], review["verdict"])
            for key in ("brier", "baseline_brier"):
                self.assertAlmostEqual(snapshot[key], review[key])

    def test_skip_known_ignores_a_previously_detected_pair_even_if_the_sign_changes(self):
        stable = bench.sample(6, "stable")[0]
        emerging, _, new = bench.sample(6, "emerging_05")
        relearn = bench.sample(6, "relearn")[0]
        self.assertIsNone(bench.choose(stable[:192])["skip_known"])
        self.assertIsNone(bench.choose(relearn[:192])["skip_known"])
        self.assertEqual(bench.choose(emerging[:192])["skip_known"], new)

    def test_scoring_and_reversal_leave_decisions_alone(self):
        normal, _ = bench.trial(*bench.sample(6, "emerging_05"))
        flipped, _ = bench.trial(*bench.sample(6, "reversal"))
        for arm in bench.ARMS:
            self.assertEqual(bench.edge(normal[arm]), bench.edge(flipped[arm]))
        row = normal["progress"]
        self.assertTrue(row["new"])
        self.assertLess(row["native_brier"], flipped["progress"]["native_brier"])
        self.assertFalse(flipped["progress"]["native_supported"])
        empty = {"progress": None}
        card = bench.summarize([(normal, False), (flipped, False), (empty, False)], "progress")
        self.assertEqual((card["quiet"], card["new"], card["new_supported"]), (1, 2, 1))
        self.assertAlmostEqual(card["brier"], (row["brier"] + flipped["progress"]["brier"]) / 2, places=5)
        self.assertIsNone(bench.summarize([(empty, False)], "progress")["brier"])

    def test_reproducible_cli_and_no_signal_controls(self):
        out = StringIO()
        with patch("sys.argv", ["bench", "--seeds", "2", "--start-seed", "5"]), redirect_stdout(out):
            bench.main()
        report = json.loads(out.getvalue())
        self.assertEqual(report, bench.evaluate(2, 5))
        scores = report["scenarios"]
        self.assertEqual(set(scores), set(bench.SCENARIOS))
        for name in ("iid", "stable"):
            self.assertEqual(scores[name]["progress"]["quiet"], 2)
            self.assertEqual(scores[name]["surprise"]["quiet"], 0)
        self.assertGreater(scores["emerging_05"]["progress"]["new"], 0)
        for args in ((0, 0), (1, -1)):
            with self.assertRaises(ValueError):
                bench.evaluate(*args)
