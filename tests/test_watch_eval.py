from unittest import TestCase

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

        def trial(at, fields, verdict="persisted"):
            updates = [dict(action="ask", at=at, fields=fields)]
            if verdict:
                updates.append(dict(action="review", at=at + 16, verdict=verdict))
            return pair, updates

        trials = [(pair, []), trial(192, pair), trial(208, ("b", "a")),
                  trial(208, ("a",)), trial(208, ("a", "c")),
                  trial(224, pair, "not_repeated"), trial(240, pair, "insufficient"),
                  trial(512, pair, None)]
        counts = bench.summarize(trials, "reversal", review=True)
        self.assertEqual(counts, dict(asked=7, before_change=1, on_pair=5, picked_pair=4,
                                      median_delay_events=40, persisted_pair=1, pending=1,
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
