from contextlib import redirect_stdout
from io import StringIO
import json
from unittest import TestCase
from unittest.mock import patch

from tools import evaluate_watch as bench


class WatchEvaluation(TestCase):
    def test_paired_streams_match_outside_the_intervention(self):
        stable, pair = bench.sample(1, "stable")
        self.assertEqual((stable, pair), bench.sample(1, "stable"))
        self.assertNotEqual(pair, bench.sample(2, "stable")[1])
        self.assertEqual([e["id"] for e in stable], [f"e{i}" for i in range(1, 513)])
        left, right = pair
        for scenario in bench.SCENARIOS:
            with self.subTest(scenario=scenario):
                events, target = bench.sample(1, scenario)
                if scenario == "independent":
                    self.assertIsNone(target)
                else:
                    self.assertEqual(target, pair)
                    self.assertEqual(events[:192], stable[:192])
                for original, event in zip(stable, events, strict=True):
                    row = event["facts"]
                    self.assertEqual(tuple(row), bench.FIELDS)
                    self.assertTrue(all(type(value) is bool for value in row.values()))
                    self.assertEqual(original["facts"] | {right: row[right]}, row)
                if scenario == "single":
                    self.assertNotEqual(events[192]["facts"][left], events[192]["facts"][right])
                    self.assertEqual(events[193:], stable[193:])
                if scenario == "burst":
                    self.assertEqual(events[192:208], bench.sample(1, "reversal")[0][192:208])
                    self.assertEqual(events[208:], stable[208:])

    def test_offset_moves_the_change_without_shifting_the_noise_or_batch_grid(self):
        stable, pair = bench.sample(1, "stable")
        left, right = pair
        for offset in (0, 1, 8, 15):
            with self.subTest(offset=offset):
                prefix = 192 + offset
                reversal, _ = bench.sample(1, "reversal", offset)
                self.assertEqual(reversal[:prefix], stable[:prefix])
                self.assertEqual(reversal[prefix:], bench.sample(1, "reversal")[0][prefix:])
                burst, _ = bench.sample(1, "burst", offset)
                self.assertEqual(burst, reversal[:prefix + 16] + stable[prefix + 16:])
                single, _ = bench.sample(1, "single", offset)
                self.assertEqual(single[:prefix], stable[:prefix])
                self.assertEqual(single[prefix + 1:], stable[prefix + 1:])
                facts = single[prefix]["facts"]
                self.assertNotEqual(facts[left], facts[right])
        for invalid in (-1, 16, True, 1.5):
            with self.assertRaisesRegex(ValueError, "offset"):
                bench.evaluate(1, offset=invalid)

    def test_scoring_includes_the_last_affected_block_and_excludes_later_questions(self):
        pair = ("x", "y")
        trials = [(pair, [dict(action="ask", fields=pair, at=at)]) for at in (200, 201, 208, 224, 225)]
        burst = bench.summarize(trials, "burst", review=False, offset=8)
        self.assertEqual((burst["before_change"], burst["picked_pair"], burst["median_delay_events"]),
                         (1, 3, 8))
        single = bench.summarize(trials, "single", review=False, offset=8)
        self.assertEqual(single["picked_pair"], 2)
        self.assertNotIn("predictions_met", single)

    def test_cli_offset_report_is_reproducible(self):
        output = StringIO()
        with patch("sys.argv", ["evaluate_watch", "--offset", "8", "--seeds", "2"]), redirect_stdout(output):
            bench.main()
        report = json.loads(output.getvalue())
        self.assertEqual(report, bench.evaluate(2, offset=8))
        self.assertEqual((report["offset"], report["change_at"]), (8, 201))
        self.assertIn("predictions_met", report["burst"]["watch"])

    def test_baseline_learns_the_pair_and_stops_at_first_exception(self):
        events, pair = bench.sample(1, "stable")
        left, right = pair
        expected = next(i for i, event in enumerate(events[64:], 65)
                        if event["facts"][left] != event["facts"][right])
        ask, = bench.first_exception(events)
        self.assertEqual(set(ask["fields"]), set(pair))
        self.assertEqual(ask["at"], expected)
        self.assertEqual(bench.first_exception(events[:expected - 1]), [])

    def test_only_timely_questions_about_both_fields_count(self):
        pair = ("a", "b")

        def trial(at, fields, verdict="persisted", met=True):
            updates = [dict(action="ask", at=at, fields=fields)]
            if verdict:
                updates.append(dict(action="review", at=at + 16, verdict=verdict, prediction_met=met))
            return pair, updates

        trials = [(pair, []), trial(192, pair), trial(208, ("b", "a")),
                  trial(208, ("a",)), trial(208, ("a", "c")),
                  trial(224, pair, "not_repeated", False), trial(240, pair, "insufficient", True),
                  trial(512, pair, None)]
        counts = bench.summarize(trials, "reversal", review=True)
        self.assertEqual(counts, dict(asked=7, before_change=1, on_pair=5, picked_pair=4,
                                      median_delay_events=40, persisted_pair=1, predictions_met=5, pending=1,
                                      verdicts=dict(persisted=4, not_repeated=1, insufficient=1)))
        burst = bench.summarize(trials, "burst", review=True)
        self.assertEqual((burst["picked_pair"], burst["median_delay_events"]), (1, 16))
        stable = bench.summarize(trials, "stable", review=True)
        self.assertEqual(stable["picked_pair"], 0)
        self.assertIsNone(stable["median_delay_events"])
        with self.assertRaisesRegex(ValueError, "at most one"):
            bench.summarize([(pair, [dict(action="ask")] * 2)], "stable", review=True)

    def test_real_monitor_distinguishes_transient_and_lasting_changes(self):
        report = bench.evaluate(seeds=3)
        for scenario in bench.SCENARIOS:
            counts = report[scenario]["watch"]
            self.assertEqual(counts["asked"], sum(counts["verdicts"].values()) + counts["pending"])
            self.assertLessEqual(counts["asked"], 3)
        self.assertGreater(report["stable"]["first_exception"]["before_change"], 0)
        self.assertEqual(report["stable"]["watch"]["asked"], 0)
        self.assertEqual(report["independent"]["watch"]["asked"], 0)
        self.assertGreater(report["burst"]["watch"]["picked_pair"], 0)
        self.assertEqual(report["burst"]["watch"]["persisted_pair"], 0)
        self.assertGreater(report["reversal"]["watch"]["persisted_pair"], 0)
