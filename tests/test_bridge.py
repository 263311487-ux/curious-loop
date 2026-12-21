"""Check paired predictions and their history offline through the CLI."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from curious import engine
from test_cli import call


CASES = json.loads(Path("curious/data/bridge.json").read_text(encoding="utf8"))
CASE = CASES["en"]
MODEL = ("--ollama", "local")


def inputs(root, order="ab"):
    return tuple(arg for flag, ext in (("--notes", "md"), ("--table", "csv"))
                 for key in order for arg in (flag, root / f"{key}.{ext}"))


def sample(root, case=CASE, alternate=False):
    root.mkdir()
    for key in "ab":
        for field, ext in (("notes", "md"), ("csv", "csv")):
            text = case["alternative"] if alternate and (key, field) == ("b", "csv") else case[key][field]
            with (root / f"{key}.{ext}").open("x", encoding="utf8", newline="") as stream:
                stream.write(text)
    with (root / "reply.json").open("x", encoding="utf8") as stream:
        stream.write(case["proposal"])


class Bridge(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.project = self.root / "project"
        sample(self.project)
        self.files = inputs(self.project)
        self.book = self.root / "book"
        self.memory = ("--memory", self.book)
        self.replay = (*self.files, "--proposal", self.project / "reply.json", *self.memory)
        self.recheck = (*self.files, "--recheck", *self.memory)
        model = patch("curious.ollama.propose", return_value=CASE["proposal"])
        self.model = model.start()
        self.addCleanup(model.stop)

    def fetch(self, *args):
        code, out, err = call("bridge", *args, "--json")
        self.assertEqual((code, err), (0, ""), err)
        return json.loads(out)

    def changed(self, updates):
        """Present fresh contents at the same selected paths without changing any file."""
        read = engine.read
        changes = {self.project / name: text for name, text in updates.items()}
        return patch("curious.engine.read", side_effect=lambda p: changes[p] if p in changes else read(p))

    def test_demo_changes_only_the_second_sample(self):
        original, = self.fetch("--demo")
        alternate, = self.fetch("--demo", "--alternate")
        self.assertEqual(original["kind"], "bridge")
        self.assertEqual(original["status"], "counterexample")
        self.assertEqual(alternate["status"], "measured")
        self.assertEqual(original["proposal"], alternate["proposal"])
        self.assertEqual(original["checks"]["a"], alternate["checks"]["a"])
        self.assertIn("half_tray 4 < full_tray 7", original["checks"]["a"]["evidence"])
        self.assertIn("cover_first 5 > all_images 3", original["checks"]["b"]["evidence"])
        self.assertIn("cover_first 2 < all_images 3", alternate["checks"]["b"]["evidence"])
        self.assertEqual(self.fetch("--demo"), [original])
        self.model.assert_not_called()

    def test_prompt_and_model_receive_only_numbered_notes_and_schemas(self):
        code, prompt, err = call("bridge", *self.files, "--prompt")
        self.assertEqual(code, 0, err)
        self.model.assert_not_called()
        payload = json.loads(prompt.split("\nData: ")[1])
        schemas = {"a": {"groups": ["full_tray", "half_tray"], "columns": ["wait_min"], "rows": 8},
                   "b": {"groups": ["all_images", "cover_first"], "columns": ["preview_s"], "rows": 8}}
        self.assertEqual(payload, {k: {"schema": schemas[k], "notes": [
            {"line": i, "text": line} for i, line in enumerate(CASE[k]["notes"].splitlines(), 1)
        ]} for k in "ab"})
        for fragment in ("a.md", "b.csv", self.root.name, "half_tray,3", "cover_first,4"):
            self.assertNotIn(fragment, prompt)
        with self.changed({"b.csv": CASE["alternative"]}):
            row, = self.fetch(*self.files, *MODEL)
        self.model.assert_called_once_with(prompt.rstrip("\n"), "local")
        self.assertEqual(row["status"], "measured")
        self.assertEqual(row["origin"], "Ollama · local")
        self.assertFalse(self.book.exists())

    def test_chinese_proposal_and_citations_survive_replay(self):
        project = self.root / "zh"
        sample(project, CASES["zh"])
        row, = self.fetch(*inputs(project), "--proposal", project / "reply.json")
        item = json.loads(CASES["zh"]["proposal"])
        self.assertEqual(row["observation"], item["mechanism"])
        for key in "ab":
            self.assertEqual(row["checks"][key]["source"], f"{key}.md:1")
            self.assertIn(item[key]["quote"], [step["detail"] for step in row["steps"]])
        self.model.assert_not_called()

    def test_reject_invalid_modes_and_reused_files_before_model_or_write(self):
        for args in (("--demo", *self.memory), ("--demo", *self.files), (*self.files, "--prompt", "--json"),
                     (*self.files, "--prompt", *self.memory), (*self.files, "--alternate", *MODEL),
                     (*self.files, "--recheck"), self.recheck, (*self.files[:-2], *MODEL),
                     (*self.files, *MODEL, "--memory", self.project / "a.md"),
                     (*self.files[:-1], self.project / "a.md", *MODEL)):
            with self.subTest(args=args):
                self.assertEqual(call("bridge", *args)[0], 2)
        for args in (self.files, (*self.files, "--prompt", *MODEL)):
            with self.subTest(args=args), self.assertRaises(SystemExit) as error:
                call("bridge", *args)
            self.assertEqual(error.exception.code, 2)
        self.model.assert_not_called()
        self.assertFalse(self.book.exists())

    def test_validate_both_notes_and_both_tables_before_model(self):
        for name, content in (("a.md", "  "), ("b.md", "x\n" * 201), ("a.md", "字" * 2731),
                              ("a.md", CASE["b"]["notes"]), ("a.csv", CASE["b"]["csv"]),
                              ("a.md", "Copied\n" + CASE["b"]["csv"].replace("\n", "\r\n")),
                              ("b.md", CASE["a"]["csv"]), ("b.csv", "group,x\none,NaN")):
            with self.subTest(name=name, length=len(content)), self.changed({name: content}):
                self.assertEqual(call("bridge", *self.files, *MODEL, *self.memory)[0], 2)
        self.model.assert_not_called()
        self.assertFalse(self.book.exists())

    def test_exact_note_line_quote_and_reply_limits_are_accepted(self):
        item = json.loads(CASE["proposal"])
        item["a"].update(line=200, quote="字" * 400)
        item["b"]["quote"] = "view"
        note = "\n" * 199 + item["a"]["quote"]
        note += "x" * (8192 - len(note.encode()))
        self.model.return_value = json.dumps(item).ljust(16384)
        with self.changed({"a.md": note}):
            row, = self.fetch(*self.files, *MODEL)
        self.assertEqual(row["checks"]["a"]["source"], "a.md:200")
        self.assertEqual(row["proposal"], item)

    def test_empty_reply_and_malformed_proposals_never_save_a_partial_result(self):
        self.model.return_value = "{}"
        self.assertEqual(self.fetch(*self.files, *MODEL, *self.memory), [])
        self.assertFalse(self.book.exists())
        item = json.loads(CASE["proposal"])
        bad = ["[]", "not JSON", " " * 16383 + "{}", CASE["proposal"].replace('"line":', '"line": 1, "line":'),
               json.dumps({**item, "status": "measured"}), json.dumps({**item, "mechanism": "x" * 401}),
               json.dumps({**item, "question": "two\nlines"}), json.dumps({**item, "falsifier": ""})]
        for key in "ab":
            part = item[key]
            for change in ({"line": True}, {"line": 0}, {"line": 2}, {"quote": part["quote"][:3]},
                           {"quote": "Invented words"}, {"evidence": "invented"},
                           {"test": {**part["test"], "relation": "le"}},
                           {"test": {**part["test"], "left": part["test"]["right"]}},
                           {"test": {**part["test"], "metric": "unknown"}}):
                bad.append(json.dumps({**item, key: {**part, **change}}))
        for reply in bad:
            with self.subTest(reply=reply[:250]):
                self.model.return_value = reply
                self.assertEqual(call("bridge", *self.files, *MODEL, *self.memory)[0], 2)
        self.assertEqual(list(self.book.glob("*.json")), [])

    def test_recheck_follows_latest_even_when_original_outcome_returns(self):
        first, = self.fetch(*self.replay)
        self.assertEqual(self.fetch(*self.replay), [])
        self.assertEqual(self.fetch(*self.recheck), [])
        with self.changed({"b.csv": CASE["alternative"]}):
            second, = self.fetch(*self.recheck)
            self.assertEqual(self.fetch(*self.recheck), [])
        third, = self.fetch(*self.recheck)
        self.assertEqual([r["status"] for r in (first, second, third)],
                         ["counterexample", "measured", "counterexample"])
        for prior, row in ((first, second), (second, third)):
            self.assertEqual(row["parent"], prior["id"])
            self.assertEqual(row["prior_status"], prior["status"])
            self.assertEqual(row["prior_checks"], prior["checks"])
            self.assertEqual(row["prior_evidence"], prior["evidence"])
            self.assertEqual(row["proposal"], prior["proposal"])
        self.assertNotEqual(first["id"], third["id"])
        self.assertEqual(first["checks"], third["checks"])
        self.assertEqual(engine.Notebook(self.book).load()[0], [first, second, third])
        self.model.assert_not_called()

    def test_recheck_keeps_original_roles_and_relocates_unique_quotes(self):
        first, = self.fetch(*self.replay)
        swapped = (*inputs(self.project, "ba"), "--recheck", *self.memory)
        with self.changed({"a.md": "\n" + CASE["a"]["notes"], "b.csv": CASE["alternative"]}):
            second, = self.fetch(*swapped)
            self.assertEqual(self.fetch(*self.recheck), [])
        self.assertEqual(second["parent"], first["id"])
        self.assertEqual(second["checks"]["a"]["source"], "a.md:2")
        self.assertEqual(second["checks"]["b"]["source"], "b.md:1")
        self.assertEqual(second["proposal"]["a"]["line"], 2)
        self.assertEqual(second["thread"], first["thread"])
        self.assertEqual(second["prediction"], first["prediction"])
        self.assertEqual(second["status"], "measured")

    def test_unavailable_or_ambiguous_support_does_not_count_as_failure(self):
        first, = self.fetch(*self.replay)
        for changes in ({"a.md": "Removed"}, {"a.md": "\n" + 2 * CASE["a"]["notes"]},
                        {"a.csv": CASE["a"]["csv"].replace("wait_min", "cost")},
                        {"a.csv": CASE["a"]["csv"].replace("full_tray", "other")}):
            with self.subTest(changes=changes), self.changed({**changes, "b.csv": CASE["alternative"]}):
                self.assertEqual(self.fetch(*self.recheck), [])
        self.assertEqual(engine.Notebook(self.book).load()[0], [first])

    def test_reordering_rows_is_silent_but_count_or_mean_changes_matter(self):
        first, = self.fetch(*self.replay)
        header, *rows = CASE["a"]["csv"].splitlines()
        with self.changed({"a.csv": "\n".join([header, *reversed(rows)])}):
            self.assertEqual(self.fetch(*self.recheck), [])
        larger = CASE["a"]["csv"] + "half_tray,4\n"
        with self.changed({"a.csv": larger}):
            second, = self.fetch(*self.recheck)
        self.assertEqual(second["evidence"], first["evidence"])
        self.assertEqual(second["checks"]["a"]["counts"], {"left": 5, "right": 4})
        self.assertIn("half_tray had 4", second["steps"][-1]["detail"])
        with self.changed({"a.csv": larger.replace("half_tray,3", "half_tray,2")}):
            third, = self.fetch(*self.recheck)
        self.assertEqual(third["parent"], second["id"])
        self.assertEqual(third["status"], second["status"])
        self.assertIn("half_tray 3.8 < full_tray 7", third["evidence"])

    def test_dismissal_stops_recheck_and_resubmission_on_fresh_data(self):
        first, = self.fetch(*self.replay)
        code, _, err = call("record", first["id"], *self.memory, "--result", "Dropped",
                            "--evidence", "Decision", "--outcome", "dismissed")
        self.assertEqual(code, 0, err)
        with self.changed({"b.csv": CASE["alternative"]}):
            self.assertEqual(self.fetch(*self.recheck), [])
            self.assertEqual(self.fetch(*self.replay), [])
        self.assertEqual(engine.Notebook(self.book).load()[0], [first])

    def test_swapping_pairs_cannot_reverse_a_saved_prediction(self):
        first, = self.fetch(*self.replay)
        item = json.loads(CASE["proposal"])
        item["b"]["test"]["relation"] = "gt"
        for order in ("ab", "ba"):
            self.model.return_value = json.dumps({**item, "a": item[order[0]], "b": item[order[1]]})
            with self.subTest(order=order):
                self.assertEqual(call("bridge", *inputs(self.project, order), *MODEL, *self.memory)[0], 2)
        self.assertEqual(engine.Notebook(self.book).load()[0], [first])

    def test_same_filenames_in_another_project_do_not_share_history(self):
        first, = self.fetch(*self.replay)
        other = self.root / "unrelated"
        sample(other, alternate=True)
        self.assertEqual(self.fetch(*inputs(other), "--recheck", *self.memory), [])
        second, = self.fetch(*inputs(other), "--proposal", other / "reply.json", *self.memory)
        self.assertNotEqual(second["scope"], first["scope"])
        self.assertNotIn("parent", second)
        self.assertNotIn(self.root.name, json.dumps([first, second]))
        self.assertEqual(self.fetch(*self.recheck), [])
        self.assertEqual(engine.Notebook(self.book).load()[0], [first, second])
