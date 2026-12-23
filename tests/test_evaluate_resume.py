"""Check the paired streams, review boundaries and denominators of the resume study."""

from contextlib import redirect_stdout
from io import StringIO
import json
from unittest import TestCase
from unittest.mock import patch

from tools import evaluate_resume as bench


class ResumeEvaluation(TestCase):
    def test_paired_streams_differ_only_on_the_prescribed_second_events(self):
        for seed in (0, 1, 2):
            stable, edge = bench.sample(seed, "stable", 0.05)
            before = stable[0]["events"] + stable[1]["events"]
            self.assertEqual(len({event["id"] for event in before}), 704)
            for name, (start, stop) in bench.WINDOWS.items():
                turns, label = bench.sample(seed, name, 0.05)
                self.assertEqual(label, edge)
                self.assertEqual(turns[0], stable[0])
                if name == "dismiss":
                    self.assertEqual(turns[1], dict(dismiss=edge[1]))
                after = turns[0]["events"] + turns[-1]["events"]
                for n, (left, right) in enumerate(zip(before, after, strict=True), 1):
                    changed = start < n <= stop and n % 2 == 0
                    if changed:
                        facts = left["facts"]
                        self.assertEqual(right["facts"], facts | {edge[1]: not facts[edge[1]]})
                    else:
                        self.assertEqual(right, left)

    def test_noise_free_labels_and_independent_distractors(self):
        turns, (a, b, direction) = bench.sample(8, "sustained", 0)
        events = turns[0]["events"] + turns[-1]["events"]
        hits = []
        for i in range(0, len(events), 2):
            now, later = (row["facts"] for row in events[i:i + 2])
            self.assertEqual(set(now), set(bench.FIELDS))
            if i >= 64:
                self.assertEqual(now[a] == later[b], (direction == "same") != (i >= 256))
            hits.append({(x, y) for x in now for y in later if x != y and now[x] == later[y]})
        # A different pair always matches. No planted link across pair boundaries.
        fixed, = set.intersection(*hits)
        self.assertFalse(set(fixed).intersection((a, b)))
        for x, y in ((a, b), fixed):
            cross = [events[i]["facts"][x] == events[i + 1]["facts"][y] for i in range(1, 703, 2)]
            self.assertTrue(0.35 < sum(cross) / len(cross) < 0.65)

    def test_retirement_changes_only_the_opportunity_to_reopen(self):
        turns, edge = bench.sample(7, "sustained", 0)
        updates = bench.replay(turns)
        baseline = bench.replay(turns, retire=True)
        self.assertEqual([(u["action"], u["at"]) for u in updates],
                         [("ask", 192), ("review", 256), ("ask", 384), ("review", 448)])
        self.assertEqual(baseline, updates[:2])
        card = bench.score(updates, edge, "sustained")
        self.assertTrue(card["both_supported"])
        self.assertFalse(card["false_reopen"])
        self.assertFalse(bench.score(baseline, edge, "sustained")["reverse_supported"])
        events = turns[0]["events"] + turns[-1]["events"]
        split = [dict(events=events[i:i + 64]) for i in range(0, 704, 64)]
        self.assertEqual(bench.replay(split), updates)
        self.assertEqual(bench.replay(split, retire=True), baseline)

    def test_a_two_batch_pulse_can_fool_selection_but_fails_fresh_review(self):
        sustained, edge = bench.sample(7, "sustained", 0)
        pulse, _ = bench.sample(7, "two_batch", 0)
        before = bench.replay(sustained)
        after = bench.replay(pulse)
        self.assertEqual(before[:3], after[:3])
        self.assertEqual(after[3]["verdict"], "rejected")
        card = bench.score(after, edge, "two_batch")
        self.assertTrue(card["false_reopen"])
        self.assertFalse(card["false_supported"])
        self.assertFalse(card["correct_reopen"])
        self.assertFalse(bench.score([], edge, "sustained")["initial_ask"])
        self.assertFalse(bench.score(before[:-1], edge, "sustained")["reopen_supported"])
        self.assertFalse(bench.score(before[2:], edge, "sustained")["both_supported"])

    def test_dismissal_checks_both_ends_and_counts_late_first_discoveries_separately(self):
        turns, edge = bench.sample(7, "dismiss", 0)
        updates = bench.replay(turns)
        self.assertEqual([u["action"] for u in updates], ["ask", "dismissed"])
        self.assertFalse(bench.score(updates, edge, "dismiss")["interrupted"])
        full = bench.replay(bench.sample(7, "sustained", 0)[0])
        for leaked in (full[1], dict(full[2], source=edge[1], target=edge[0])):
            self.assertTrue(bench.score(updates + [leaked], edge, "dismiss")["interrupted"])
        first = [dict(u, reopened=False) for u in full[2:]]
        card = bench.score(first, edge, "sustained")
        self.assertFalse(card["correct_reopen"])
        self.assertTrue(card["reverse_supported"])

    def test_cli_is_seeded_and_all_streams_stay_in_the_denominator(self):
        out = StringIO()
        with patch("sys.argv", ["bench", "--seeds", "2", "--start-seed", "5"]), redirect_stdout(out):
            bench.main()
        report = json.loads(out.getvalue())
        self.assertEqual(report, bench.evaluate(2, 5))
        self.assertEqual(report["streams_per_cell"], 2)
        for rows in report["scenarios"].values():
            self.assertEqual(set(rows), set(bench.WINDOWS))
            self.assertEqual(len({row["initial_ask"] for row in rows.values()}), 1)
            self.assertEqual(rows["dismiss"]["interrupted"], 0)
            for row in rows.values():
                self.assertLessEqual(row["both_supported"], row["initial_supported"])
                self.assertLessEqual(row["both_supported"], row["reopen_supported"])
                self.assertLessEqual(row["reopen_supported"], row["correct_reopen"])
                self.assertLessEqual(row["correct_reopen"], 2)
        for args in ((0, 0), (1, -1)):
            with self.assertRaises(ValueError):
                bench.evaluate(*args)
