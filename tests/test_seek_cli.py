"""Exercise the seek demo, private model handoff and offline export via the CLI."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from curious import engine, holdout, seek
from test_cli import call


SAMPLE = json.loads(Path("curious/data/seek.json").read_text(encoding="utf8"))["en"]
NOTES = Path("examples/pilot.md")
TABLE = Path("examples/pilot.csv")
INPUTS = ("--notes", NOTES, "--table", TABLE)
SAVED = ("--proposal", Path("examples/pilot.hypotheses.json"))
MODEL = ("--ollama", "local")


class SeekCLI(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.book = self.root / "private"
        self.memory = ("--memory", self.book)
        model = patch("curious.ollama.propose", return_value=json.dumps(SAMPLE["proposal"]))
        self.model = model.start()
        self.addCleanup(model.stop)

    def fetch(self, *args):
        code, out, err = call("seek", *args, "--json")
        self.assertEqual((code, err), (0, ""), err)
        return json.loads(out)

    def reject(self, *args):
        # argparse exits for conflicting modes. Application validation returns a code.
        try:
            code, _, _ = call("seek", *args)
        except SystemExit as exc:
            code = exc.code
        self.assertEqual(code, 2)

    def changed(self, path, text):
        read = engine.read
        return patch("curious.engine.read", side_effect=lambda p: text if p == path else read(p))

    def test_demo_preserves_the_early_plan_separately_from_the_audit(self):
        for source, flags, survivor in (("csv", (), [3]), ("alternative", ("--alternate",), [1]),
                                        ("unexpected", ("--unexpected",), [])):
            with self.subTest(source=source):
                data = holdout.Table(SAMPLE[source])
                expected = seek.plan(SAMPLE["proposal"], data)
                early, = self.fetch("--demo", *flags)
                full, = self.fetch("--demo", *flags, "--audit")
                for row in (early, full):
                    self.assertEqual(row["kind"], "seek")
                    self.assertEqual(row["origin"], "Saved agent proposal")
                    self.assertEqual(row["plan"], expected)
                self.assertNotIn("audit", early)
                self.assertEqual(early["remaining"], expected["remaining"])
                self.assertEqual(early["status"], "inconclusive")
                self.assertEqual(full["audit"], seek.audit(SAMPLE["proposal"], data, expected))
                self.assertEqual(full["remaining"], survivor)
                self.assertEqual(full["status"], "measured" if survivor else "counterexample")
        self.model.assert_not_called()

    def test_preference_breaks_a_tie_and_budget_limits_checks(self):
        for budget in (1, 2, 3):
            with self.subTest(budget=budget):
                row, = self.fetch("--demo", "--budget", budget, "--prefer", "corrections")
                expected = seek.plan(SAMPLE["proposal"], holdout.Table(SAMPLE["csv"]), budget, "corrections")
                self.assertEqual(row["plan"], expected)
                self.assertEqual(expected["steps"][0]["metric"], "corrections")
                self.assertEqual(row["remaining"], [1, 3] if budget == 1 else [3])
                self.assertEqual(row["status"], "inconclusive")
        code, out, err = call("seek", "--demo", "--unexpected", "--audit")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("[COUNTEREXAMPLE]", out)
        self.assertIn(SAMPLE["proposal"]["question"], out)

    def test_single_metric_can_finish_without_a_separate_audit(self):
        scenarios = [{"name": sign, "prediction": {"close_s": sign}} for sign in ("gt", "lt")]
        self.model.return_value = json.dumps(dict(SAMPLE["proposal"], hypotheses=scenarios))
        for value, status, survivors in ((2, "measured", [0]), (1, "counterexample", [])):
            csv = f"group,close_s\nlive,{value}\nlive,{value}\ncomplete,1\ncomplete,1"
            with self.subTest(value=value), self.changed(TABLE, csv):
                row, = self.fetch(*INPUTS, *MODEL)
                self.assertEqual((row["status"], row["remaining"]), (status, survivors))

    def test_prompt_and_model_receive_only_numbered_notes_and_schema(self):
        code, prompt, err = call("seek", *INPUTS, "--prompt")
        self.assertEqual((code, err), (0, ""))
        self.model.assert_not_called()
        payload = json.loads(prompt.split("\nData: ")[1])
        notes = [{"line": i, "text": text} for i, text in enumerate(SAMPLE["notes"].splitlines(), 1)]
        schema = {"columns": ["first_text_s", "close_s", "corrections"],
                  "groups": ["complete", "live"], "rows": 8}
        self.assertEqual(payload, {"notes": notes, "schema": schema})
        for fragment in (NOTES.name, TABLE.name, "live,1,52", "complete,6,38", SAMPLE["proposal"]["question"]):
            self.assertNotIn(fragment, prompt)
        # Same schema, different path and measurements. The model gets the same text.
        row, = self.fetch("--notes", NOTES, "--table", "examples/revised/pilot.csv", *MODEL)
        self.model.assert_called_once_with(prompt.rstrip("\n"), "local")
        self.assertEqual(row["origin"], "Ollama · local")
        self.assertEqual(row["remaining"], [1])

    def test_saved_proposal_replays_offline_and_only_records_on_request(self):
        self.assertEqual(json.loads(SAVED[1].read_text(encoding="utf8")), SAMPLE["proposal"])
        with patch("curious.engine.Notebook") as notebook:
            row, = self.fetch(*INPUTS, *SAVED, "--audit")
            notebook.assert_not_called()
        self.assertEqual(row["origin"], "Supplied JSON")
        self.assertEqual(row["status"], "measured")
        self.assertEqual(row["remaining"], [3])
        saved, = self.fetch(*INPUTS, *SAVED, "--audit", *self.memory)
        self.assertEqual(engine.Notebook(self.book).load()[0], [saved])
        self.model.assert_not_called()

    def test_abstention_or_invalid_reply_never_creates_a_notebook(self):
        self.model.return_value = "{}"
        self.assertEqual(self.fetch(*INPUTS, *MODEL, *self.memory), [])
        for reply in ("not JSON", json.dumps(dict(SAMPLE["proposal"], quote="Invented words")),
                      json.dumps(dict(SAMPLE["proposal"], status="measured"))):
            with self.subTest(reply=reply[:80]):
                self.model.return_value = reply
                self.reject(*INPUTS, *MODEL, *self.memory)
        self.assertFalse(self.book.exists())

    def test_reject_invalid_inputs_before_model_or_write(self):
        for path, text in ((NOTES, "  "), (NOTES, SAMPLE["notes"] + SAMPLE["csv"]),
                           (NOTES, "group,score\nlive,12345"), (TABLE, "group,x\nA,NaN")):
            with self.subTest(path=path, text=text[:30]), self.changed(path, text):
                self.reject(*INPUTS, *MODEL, *self.memory)
        self.model.assert_not_called()
        self.assertFalse(self.book.exists())

    def test_invalid_modes_and_options_are_rejected_before_side_effects(self):
        target = self.root / "invalid.html"
        for mode in (SAVED, MODEL, ("--recheck",), ("--demo",), ("--html", target)):
            with self.subTest(mode=mode):
                self.reject(*INPUTS, "--prompt", *mode)
        for args in (INPUTS, ("--demo", *INPUTS), ("--demo", *self.memory),
                     ("--demo", "--alternate", "--unexpected"), ("--demo", "--budget", 0),
                     ("--demo", "--budget", 4), ("--demo", "--prefer", "missing"),
                     (*INPUTS, "--prompt", "--json"), (*INPUTS, "--prompt", *self.memory),
                     (*INPUTS, *MODEL, "--alternate"), (*INPUTS, *MODEL, "--unexpected"),
                     ("--notes", NOTES, *MODEL), ("--table", TABLE, *MODEL)):
            with self.subTest(args=args):
                self.reject(*args)
        self.assertFalse(target.exists())
        self.assertFalse(self.book.exists())
        self.model.assert_not_called()

    def test_html_export_is_self_contained_and_create_only(self):
        target = self.root / "offline.html"
        self.reject("--html", self.root / "wrong.txt")
        for extra in (INPUTS, self.memory, ("--json",), ("--audit",)):
            with self.subTest(extra=extra):
                self.reject("--html", target, *extra)
                self.assertFalse(target.exists())
        code, _, err = call("seek", "--html", target)
        self.assertEqual((code, err), (0, ""))
        page = target.read_bytes()
        html = page.decode()
        self.assertIn("default-src 'none'", html)
        self.assertNotRegex(html, r"(?i)<script\b[^>]*\bsrc\s*=")
        self.assertIn("CuriousSeek", html)
        self.reject("--html", target)
        self.assertEqual(target.read_bytes(), page)
        self.model.assert_not_called()
