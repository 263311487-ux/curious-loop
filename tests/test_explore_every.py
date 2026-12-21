"""Periodic exploration follows saved open questions across independent runs."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from test_cli import call


class ExploreEvery(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.mem = ("--memory", self.root / "book")
        self.periodic = ("run", "--explore-every", 2, "--explain")
        self.release = ("--notes", "examples/release.md")

    def data(self, *args):
        rc, text, error = call(*args, *self.mem, "--json")
        self.assertEqual(rc, 0, error)
        return json.loads(text)

    def seed(self, *extra):
        row, = self.data("run", "--notes", "examples/previous.md")
        self.data("record", row["id"], "--outcome", "useful", "--result", "Demo",
                  "--evidence", row["source"], *extra)

    def test_schedule_restarts_and_preserves_affinity_between_explorations(self):
        self.seed()
        args = (*self.periodic, *self.release)
        rows = [self.data(*args)[0] for _ in range(3)]
        self.assertEqual([r["source"] for r in rows], ["release.md:2", "release.md:3", "release.md:4"])
        for index, row in enumerate(rows, 2):
            rank = row["ranking"]
            self.assertEqual(rank["open_index"], index)
            self.assertEqual(rank["explore_every"], 2)
            self.assertEqual(rank["exploration_due"], index % 2 == 0)
            self.assertEqual(rank["unseen_boost"], index % 2 == 0)
        self.assertEqual(self.data(*args), [])
        self.assertEqual(self.data(*args), [])
        row, = self.data(*self.periodic, "--notes", "examples/previous.md")
        self.assertEqual(row["ranking"]["open_index"], 5)
        self.assertFalse(row["ranking"]["unseen_boost"])
        self.assertTrue(all("ranking" not in r for r in self.data("history")["leads"]))

    def test_due_with_no_unseen_tags_preserves_ordinary_ranking(self):
        self.seed()
        path = self.root / "known.md"
        path.write_text("- [ ] Untagged?\n- [ ] #latency Is this a cold start?", encoding="utf8")
        row, = self.data(*self.periodic, "--notes", path)
        self.assertEqual(row["source"], "known.md:2")
        self.assertTrue(row["ranking"]["exploration_due"])
        self.assertFalse(row["ranking"]["unseen_boost"])
        next_row, = self.data(*self.periodic, "--notes", path)
        self.assertEqual(next_row["ranking"]["open_index"], 3)

    def test_manual_followup_measurements_and_inquiries_do_not_take_a_turn(self):
        self.seed("--follow-up", "Which thumbnails were slow?")
        self.data("investigate", "--notes", "examples/garden.md",
                  "--proposal", "examples/garden.proposal.json")
        args = (*self.periodic, *self.release, "--csv", "examples/results.csv")
        for kind in ("question", "reversal", "mix-check"):
            row, = self.data(*args)
            self.assertEqual(row["kind"], kind)
            self.assertNotIn("ranking", row)
        changed = self.root / "results.csv"
        changed.write_text("variant,group,successes,trials\nAtlas,Easy,1,1\n", encoding="utf8")
        revision, = self.data(*self.periodic, *self.release, "--csv", changed)
        self.assertEqual(revision["status"], "revised")
        row, = self.data(*self.periodic, *self.release)
        self.assertEqual(row["source"], "release.md:2")
        self.assertEqual(row["ranking"]["open_index"], 2)

    def test_connections_count_and_multiple_checks_reload_the_notebook(self):
        connection, = self.data("run", "--notes", "examples/garden.md", "--wander")
        self.assertEqual(connection["kind"], "connection")
        with patch("curious.__main__.time.sleep"):
            rc, text, err = call(*self.periodic, *self.release, *self.mem, "--checks", 2)
        self.assertEqual(rc, 0, err)
        self.assertIn("Open question 2", text)
        self.assertIn("Prioritized because this topic is new", text)
        self.assertIn("Open question 3", text)
        self.assertIn("Regular ranking", text)

    def test_disabled_by_default_and_large_period_is_valid(self):
        self.seed()
        row, = self.data("run", *self.release, "--explain")
        self.assertEqual(row["source"], "release.md:3")
        self.assertNotIn("explore_every", row["ranking"])
        row, = self.data("run", *self.release, "--explore-every", 100, "--explain")
        self.assertFalse(row["ranking"]["exploration_due"])

    def test_invalid_settings_do_not_create_memory(self):
        for interval, options in ((0, self.mem), (1, self.mem), (101, self.mem), (2, ()),
                                  (2, (*self.mem, "--limit", 2)), (2, (*self.mem, "--surprise"))):
            with self.subTest(interval=interval, options=options):
                rc, _, error = call("run", *self.release, "--explore-every", interval, *options)
                self.assertEqual(rc, 2)
                self.assertIn("--explore-every", error)
                self.assertFalse((self.root / "book").exists())
