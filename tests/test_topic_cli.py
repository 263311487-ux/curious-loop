"""Exercise the public entry points using fresh, separate notebooks."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from test_cli import call


class TopicCLI(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.mem = ("--memory", self.root / "demo")

    def fetch(self, *args):
        code, text, err = call(*args, *self.mem, "--json")
        self.assertEqual(code, 0, err)
        return json.loads(text)

    def seed(self):
        row, = self.fetch("run", "--notes", "examples/previous.md")
        self.assertEqual(row["id"], "9115f3d2f917bba3e4cc")
        self.fetch("record", row["id"], "--outcome", "useful", "--result", "Demo",
                   "--evidence", "previous.md line 2")

    def test_explain_matches_website_and_is_ephemeral(self):
        self.seed()
        profile, = self.fetch("interests")
        self.assertEqual(profile["topic"], "latency")
        row, = self.fetch("run", "--notes", "examples/release.md", "--explain")
        self.assertEqual(row["source"], "release.md:3")
        self.assertEqual(row["ranking"]["affinity"], 1)
        history = self.fetch("history")
        self.assertEqual(history["interests"], [profile])
        self.assertNotIn("ranking", history["leads"][-1])
        path = self.root / "export.html"
        self.assertEqual(call("history", *self.mem, "--html", path)[0], 0)
        self.assertIn("#latency", path.read_text(encoding="utf8"))

    def test_surprise_mode_chooses_unseen_open_topic(self):
        self.seed()
        row, = self.fetch("run", "--notes", "examples/release.md", "--surprise", "--explain")
        self.assertEqual(row["source"], "release.md:2")
        self.assertTrue(row["ranking"]["unseen_boost"])
        follow, = self.fetch("run", "--notes", "examples/release.md")
        self.assertEqual(follow["source"], "release.md:3")

    def test_priority_keeps_counterexample_first(self):
        self.seed()
        row, = self.fetch("run", "--notes", "examples/release.md", "--surprise",
                          "--csv", "examples/results.csv", "--explain")
        self.assertEqual(row["status"], "counterexample")
        self.assertNotIn("ranking", row)

    def test_prompt_only_exposes_interests_already_in_input(self):
        self.seed()
        def data(notes):
            code, out, err = call("investigate", "--notes", notes, *self.mem, "--prompt")
            self.assertEqual(code, 0, err)
            self.assertNotIn("thumbnails", out)
            return json.loads(out.split("\nData: ")[1])
        self.assertEqual(data("examples/release.md")["topic_preferences"], {"latency": 1})
        self.assertNotIn("topic_preferences", data("examples/garden.md"))

    def test_demo_runs_the_loop_without_memory(self):
        code, out, err = call("demo", "--loop")
        self.assertEqual(code, 0, err)
        self.assertIn("[MEASURED]", out)
        self.assertIn("STOP", out)
        self.assertFalse((self.root / "demo").exists())

    def test_public_page_matches_both_example_files(self):
        page = Path("topics.html").read_text(encoding="utf8")
        for name in ("release.md", "release.zh.md"):
            for line in Path("examples", name).read_text(encoding="utf8").splitlines()[1:]:
                self.assertIn(line.removeprefix("- [ ] "), page)
