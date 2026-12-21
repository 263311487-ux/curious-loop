"""Exercise repeated invocations against named input snapshots."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from test_cli import call

ORIGINAL = Path("examples/results.csv").read_text(encoding="utf8")
CORRECTED = ORIGINAL.replace("Birch,Hard,27", "Birch,Hard,9")


class TestLoop(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.memory = self.folder / "notebook"
        self.flags = ("--memory", self.memory, "--json")

    def invoke(self, *args):
        code, out, err = call(*args, *self.flags)
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def csv(self, snapshot):
        from curious import engine
        original = engine.read
        with patch("curious.engine.read", side_effect=lambda f: snapshot if f.name == "trial.csv"
                   else original(f)):
            return self.invoke("run", "--csv", "trial.csv")

    def test_find_test_stop_then_change_and_return(self):
        root, = self.csv(ORIGINAL)
        measured, = self.csv(ORIGINAL)
        self.assertEqual(measured["parent"], root["id"])
        self.assertEqual(measured["bounds_pp"], {"lower": "10", "upper": "10"})
        self.assertEqual(self.csv(ORIGINAL), [])
        update, = self.csv(CORRECTED)
        self.assertEqual(update["status"], "revised")
        self.assertEqual(update["parent"], root["id"])
        self.assertEqual(self.csv(CORRECTED), [])
        again, = self.csv(ORIGINAL)
        self.assertNotEqual(root["id"], again["id"])
        self.assertEqual(again["parent"], update["id"])
        new_measure, = self.csv(ORIGINAL)
        self.assertEqual(new_measure["parent"], again["id"])
        self.assertEqual(len(self.invoke("history")["leads"]), 5)

    def test_stale_followup_stays_quiet(self):
        root, = self.csv(ORIGINAL)
        self.invoke("record", root["id"], "--result", "Wait", "--evidence", "sample:1",
                    "--follow-up", "Who wins at other weights?")
        updated, = self.csv(CORRECTED)
        self.assertEqual(updated["status"], "revised")
        self.assertEqual(self.invoke("run"), [])
        self.assertEqual(self.csv(CORRECTED), [])

    def test_no_unrelated_recheck(self):
        self.csv(ORIGINAL)
        self.assertEqual(self.invoke("run", "--notes", "examples/garden.md"), [])
        self.assertEqual(self.invoke("run"), [])

    def test_pair_rechecked_only_if_supplied(self):
        docs = self.folder / "README.md"
        docs.write_text("Try \x60npm run verify\x60.", encoding="utf8")
        package = self.folder / "package.json"
        package.write_text("{}", encoding="utf8")
        args = ("run", "--notes", docs, "--manifest", package)
        prior, = self.invoke(*args)
        self.assertEqual(self.invoke("run", "--notes", docs), [])
        from curious import engine
        original = engine.read
        with patch("curious.engine.read", side_effect=lambda f: '{"scripts":{"verify":"echo ok"}}'
                   if f == package else original(f)):
            revised, = self.invoke(*args)
            self.assertEqual(revised["parent"], prior["id"])
            self.assertEqual(revised["status"], "revised")
        again, = self.invoke(*args)
        self.assertEqual(again["parent"], revised["id"])
        self.assertEqual(self.invoke(*args), [])

    def test_feedback_and_history(self):
        p = self.folder / "notes.md"
        p.write_text("- [ ] Check sizes?\n- [ ] Verify counts?\n"
                     + Path("examples/garden.md").read_text(encoding="utf8"), encoding="utf8")
        question, = self.invoke("run", "--notes", p)
        self.invoke("record", question["id"], "--result", "Checked", "--evidence", "sample",
                    "--outcome", "useful")
        second, = self.invoke("run", "--notes", p, "--wander")
        self.assertEqual(second["kind"], "question")
        self.assertEqual(self.invoke("history")["preferences"], {"question": 1})
        html = self.folder / "report.html"
        export = ("history", "--memory", self.memory, "--html", html)
        self.assertEqual(call(*export)[0], 0)
        self.assertIn(question["id"], html.read_text(encoding="utf8"))
        self.assertEqual(call(*export)[0], 2)

    def test_dismiss_auto_check(self):
        root, = self.csv(ORIGINAL)
        self.invoke("record", root["id"], "--result", "Irrelevant", "--evidence", "sample",
                    "--outcome", "dismissed")
        self.assertEqual(self.csv(ORIGINAL), [])
        revised, = self.csv(CORRECTED)
        self.assertEqual(revised["status"], "revised")

    def test_broken_entry_does_not_hide_others(self):
        self.csv(ORIGINAL)
        (self.memory / "notes.review.json").write_text("unrelated")
        (self.memory / ("f" * 20 + ".review.json")).write_text("broken")
        code, out, err = call("history", *self.flags)
        self.assertEqual(code, 0)
        self.assertIn("Skipping", err)
        self.assertNotIn("notes.review", err)
        self.assertEqual(len(json.loads(out)["leads"]), 1)

    def test_restricted_console_encoding(self):
        p = self.folder / "notes.md"
        p.write_text("- [ ] 数据是否有误？", encoding="utf8")
        proc = subprocess.run([sys.executable, "-m", "curious", "run", "--notes", str(p)],
                              env={**os.environ, "PYTHONIOENCODING": "cp1252"}, capture_output=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn(b"OPEN", proc.stdout)
