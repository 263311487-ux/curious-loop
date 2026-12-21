"""Run the foreground entry point with synthetic data and a stub proposer."""

import ast
import csv
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from curious import engine
from test_cli import call


EXAMPLES = Path("examples")
NOTES = ("--notes", EXAMPLES / "pilot.md")
PAIR = (*NOTES, "--table", EXAMPLES / "pilot.csv")
REVISED = (*NOTES, "--table", EXAMPLES / "revised/pilot.csv")
OTHER = ("--notes", EXAMPLES / "studio.md", "--notes", EXAMPLES / "greenhouse.md")
FIRST, SECOND = [(EXAMPLES / f"pilot.{p}.json").read_text(encoding="utf8")
                 for p in ("proposal", "followup")]


class Pulse(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.book = self.root / "notebook"
        self.memory = ("--memory", self.book)

    def events(self, *args):
        code, out, err = call("pulse", *args, *self.memory, "--json")
        self.assertEqual((code, err), (0, ""))
        return [json.loads(line) for line in out.splitlines()]

    def seed(self):
        code, out, err = call("investigate", *PAIR, "--proposal", EXAMPLES / "pilot.proposal.json",
                              "--proposal", EXAMPLES / "pilot.followup.json", *self.memory, "--json")
        self.assertEqual((code, err), (0, ""))
        return json.loads(out)

    def test_accelerated_demo_checks_real_inputs(self):
        with patch("curious.pulse.time.sleep") as wait, patch("curious.ollama.propose") as model:
            code, out, err = call("pulse", "--demo", "--json")
        self.assertEqual((code, err), (0, ""))
        wait.assert_not_called()
        model.assert_not_called()
        events = [json.loads(line) for line in out.splitlines()]
        self.assertEqual([e["action"] for e in events], ["report", "report", "quiet"])
        a, b, c = [e["receipt"] for e in events]
        self.assertEqual(a["prior_status"], "counterexample")
        self.assertIn("53 > complete 42", a["prior_evidence"])
        self.assertIn("34 < complete 42", a["evidence"])
        self.assertEqual(b["status"], "open")
        self.assertIn("feedback delay", b["question"])
        self.assertIsNone(c)

    def test_bundled_and_public_replays_match_examples(self):
        bundled = json.loads(Path("curious/data/pulse.json").read_text(encoding="utf8"))
        for name, text in bundled.items():
            self.assertEqual(text, (EXAMPLES / name).read_text(encoding="utf8"))
        page = Path("pulse.html").read_text(encoding="utf8")
        rows = ast.literal_eval(re.search(r"const tickets = (\[.*?\n\])", page, re.S)[1])
        live = iter(json.loads(re.search(r"const changes = (\[.*\])", page)[1]))
        for name in ("pilot.csv", "revised/pilot.csv"):
            if name.startswith("revised"):
                for row in rows:
                    if row[0] == "live":
                        row[2] = next(live)
            data = list(csv.reader(bundled[name].splitlines()))[1:]
            self.assertEqual([[group, *map(int, nums)] for group, *nums in data], rows)
        self.assertEqual(list(live), [])
        for name in ("studio.md", "greenhouse.md"):
            self.assertIn(name + ":3", page)
            quote = bundled[name].splitlines()[2].split(" #")[0].replace("`", "")
            self.assertIn(quote, page.replace("<mark>", "").replace("</mark>", ""))

    def test_real_book_restarts_restoration_and_stale_followup(self):
        first, second = self.seed()
        self.assertEqual(call("record", first["id"], *self.memory, "--result", "Observed",
                              "--evidence", "First set", "--follow-up", "Stale question?")[0], 0)
        with patch("curious.ollama.propose") as model:
            a, = self.events(*REVISED, *OTHER, "--ollama", "local")
            b, = self.events(*REVISED, *OTHER, "--ollama", "local")
            model.assert_not_called()
        self.assertEqual(a["receipt"]["parent"], first["id"])
        self.assertEqual(b["receipt"]["kind"], "connection")
        self.assertEqual(self.events(*REVISED, *OTHER), [])
        self.assertEqual(call("pulse", *REVISED, *OTHER, *self.memory), (0, "", ""))
        old, = self.events(*PAIR, *OTHER)
        self.assertEqual(old["receipt"]["parent"], a["receipt"]["id"])
        self.assertEqual(old["receipt"]["evidence"], first["evidence"])
        self.assertEqual(self.events(*PAIR, *OTHER), [])
        leads, _ = engine.Notebook(self.book).load()
        self.assertEqual(len(leads), 5)
        self.assertEqual(sum(r.get("thread") == second["thread"] for r in leads), 1)
        output = self.root / "report.html"
        self.assertEqual(call("history", *self.memory, "--html", output)[0], 0)
        self.assertIn("feedback delay", output.read_text(encoding="utf8"))

    def test_read_again_between_passes(self):
        self.seed()
        path = self.root / "pilot.csv"
        path.write_bytes((EXAMPLES / "pilot.csv").read_bytes())
        def tick(seconds):
            self.assertEqual(seconds, 5)
            path.write_bytes((EXAMPLES / "revised/pilot.csv").read_bytes())
        with patch("curious.pulse.time.sleep", side_effect=tick) as wait:
            event, = self.events(*NOTES, "--table", path, "--interval", 5, "--checks", 2)
        wait.assert_called_once()
        self.assertEqual(event["pass"], 2)
        self.assertEqual(event["receipt"]["status"], "measured")

    def test_proposal_budget_privacy_and_persistent_abstention(self):
        with patch("curious.pulse.time.sleep"), patch("curious.ollama.propose",
                                                     side_effect=[FIRST, SECOND, "{}"]) as model:
            args = (*PAIR, "--notes", EXAMPLES / "studio.md", "--ollama", "local")
            events = self.events(*args, "--model-budget", 2, "--checks", 4, "--explain")
            self.assertEqual([e["model_calls"] for e in events], [1, 1, 0, 0])
            self.assertEqual([e["model_budget_left"] for e in events], [1, 0, 0, 0])
            self.assertEqual(events[1]["receipt"]["parent"], events[0]["receipt"]["id"])
            self.assertIn("counterexample", model.call_args.args[0])
            for gen in model.call_args_list:
                self.assertNotIn("vocal", gen.args[0])
                self.assertNotIn("live,1,52", gen.args[0])
                self.assertNotIn("53 > complete", gen.args[0])
            self.assertEqual(self.events(*args, "--checks", 4), [])
            quiet, = self.events(*args, "--explain")
            self.assertEqual(quiet["model_calls"], 0)
            self.assertEqual(model.call_count, 3)
        marker, = self.book.glob("*.quiet")
        self.assertEqual(marker.read_bytes(), b"")

    def test_model_duplicate_stops_until_context_changes(self):
        self.seed()
        with patch("curious.ollama.propose", side_effect=[FIRST, "{}"]) as model:
            self.assertEqual(self.events(*PAIR, "--ollama", "local"), [])
            self.assertEqual(self.events(*PAIR, "--ollama", "local"), [])
            changed, = self.events(*REVISED, "--ollama", "local")
            self.assertEqual(changed["receipt"]["origin"], "Local recheck")
            self.assertEqual(self.events(*REVISED, "--ollama", "local"), [])
            self.assertEqual(model.call_count, 2)

    def test_saved_agent_reply_after_recheck(self):
        self.seed()
        a, = self.events(*REVISED)
        proposal = (EXAMPLES / "pilot.first-text.json").read_text(encoding="utf8")
        with patch("curious.ollama.propose", return_value=proposal) as model:
            b, = self.events(*REVISED, "--ollama", "local")
        self.assertIn("live 1.5 < complete 6", b["receipt"]["evidence"])
        self.assertEqual(b["receipt"]["parent"], a["receipt"]["id"])
        prompt = model.call_args.args[0]
        self.assertNotIn("live,1,31", prompt)
        self.assertNotIn("34 < complete", prompt)
        self.assertNotIn("53 > complete", prompt)
        recent = json.loads(prompt.split("\nData: ")[1])["previous"]
        self.assertEqual(recent[-1]["status"], "measured")

    def test_line_endings_cannot_hide_a_pasted_table(self):
        notes, table = self.root / "note.md", self.root / "tickets.csv"
        raw = (EXAMPLES / "pilot.csv").read_text(encoding="utf8").encode()
        table.write_bytes(raw)
        notes.write_bytes(b"# Heading\r\n" + raw.replace(b"\n", b"\r\n"))
        with patch("curious.ollama.propose") as send:
            for command in ("pulse", "investigate"):
                code, _, err = call(command, "--notes", notes, "--table", table,
                                    "--ollama", "local", *self.memory)
                self.assertEqual(code, 2)
                self.assertIn("Remove the held-out table", err)
            send.assert_not_called()
        self.assertFalse(self.book.exists())

    def test_bad_proposal_is_an_error_with_no_silence_marker(self):
        for answer in ("invalid", json.dumps({**json.loads(FIRST), "test": {}}),
                       json.dumps({**json.loads(FIRST), "test": ["oops"]})):
            with patch("curious.ollama.propose", return_value=answer):
                code, out, _ = call("pulse", *PAIR, *self.memory, "--ollama", "local")
            self.assertEqual((code, out), (2, ""))
            self.assertEqual(list(self.book.iterdir()), [])

    def test_rules_reuse_votes_and_periodic_novelty(self):
        initial, = self.events("--notes", EXAMPLES / "previous.md")
        self.assertEqual(call("record", initial["receipt"]["id"], *self.memory, "--result", "Yes",
                              "--outcome", "useful", "--evidence", "Vote")[0], 0)
        with patch("curious.pulse.time.sleep") as wait:
            events = self.events("--notes", EXAMPLES / "release.md", "--explain",
                                 "--checks", 4, "--explore-every", 2)
        self.assertEqual(wait.call_count, 3)
        self.assertEqual([e["receipt"]["source"] for e in events[:3]],
                         ["release.md:2", "release.md:3", "release.md:4"])
        self.assertIn("new topic", events[0]["reason"])
        self.assertEqual(events[3]["action"], "quiet")

    def test_other_local_experiments_take_precedence(self):
        with patch("curious.pulse.time.sleep"):
            events = self.events("--csv", EXAMPLES / "results.csv", "--notes", EXAMPLES / "notes.md",
                                 "--manifest", EXAMPLES / "package.json", "--checks", 5)
        self.assertEqual([e["receipt"]["kind"] for e in events],
                         ["reversal", "mix-check", "missing-script", "question"])

    def test_bad_inputs_do_not_create_memory(self):
        for args in [(), ("--demo",), (*PAIR, "--notes", EXAMPLES / "pilot.md"),
                     (*PAIR, "--model-budget", 1), (*PAIR, "--ollama", "x", "--model-budget", 4),
                     (*PAIR, "--interval", 4), (*PAIR, "--checks", 61), (*PAIR, "--explore-every", 1),
                     ("--notes", EXAMPLES / "pilot.md", "--table", EXAMPLES / "results.csv"),
                     ("--notes", self.root), ("--csv", EXAMPLES / "results.csv", "--ollama", "x")]:
            with self.subTest(args=args):
                self.assertEqual(call("pulse", *self.memory, *args)[0], 2)
                self.assertFalse(self.book.exists())
        self.assertEqual(call("pulse", *PAIR)[0], 2)
