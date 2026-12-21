"""Recheck numeric predictions from real CLI notebooks without a model."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import call as invocation, patch

from curious import engine, holdout, inquiry
from test_cli import call


NOTES = Path("examples/pilot.md")
TABLE = Path("examples/pilot.csv")
CSV = engine.read(TABLE)
TEXT = engine.read(NOTES)
CHANGED = CSV.replace("live,1,52,2", "live,1,56,-6")


class Revisit(TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.book = engine.Notebook(self.root / "book")
        code, out, err = call("investigate", "--notes", NOTES, "--table", TABLE,
                              "--proposal", "examples/pilot.proposal.json",
                              "--proposal", "examples/pilot.followup.json",
                              "--memory", self.book.root, "--json")
        self.assertEqual(code, 0, err)
        self.first, self.second = json.loads(out)

    def sample(self, text, name="pilot.csv"):
        path = self.root / name
        with path.open("x", encoding="utf8", newline="") as stream:
            stream.write(text)
        return path

    def revisit(self, table, notes=NOTES):
        return inquiry.revisit(notes, table, *self.book.load())

    def test_verdict_flip_first_one_read_and_parse_no_writes(self):
        table = self.sample(CHANGED)
        history = self.book.load()
        with patch("curious.engine.read", wraps=engine.read) as read, \
                patch("curious.holdout._parse", wraps=holdout._parse) as parse, \
                patch("curious.ollama.propose") as model:
            prepared = inquiry.inputs(NOTES, table, text=TEXT)
            rows = inquiry.revisit(NOTES, table, *history, prepared=prepared)
        self.assertEqual(read.call_args_list, [invocation(table)])
        parse.assert_called_once_with(CHANGED)
        model.assert_not_called()
        self.assertEqual(history, self.book.load())
        self.assertEqual([row["status"] for row in rows], ["counterexample", "counterexample"])
        self.assertEqual([row["prior_status"] for row in rows], ["measured", "counterexample"])
        for row, prior in zip(rows, (self.second, self.first), strict=True):
            self.assertNotIn("id", row)
            self.assertNotIn("saved_at", row)
            self.assertEqual(row["origin"], "Local recheck")
            self.assertEqual(row["snapshot"], inquiry.digest(CHANGED))
            self.assertEqual(row["parent"], prior["id"])
            self.assertEqual(row["prior_evidence"], prior["evidence"])
            for key in ("kind", "table", "scope", "thread", "test", "prediction", "question"):
                self.assertEqual(row[key], prior[key])
        engine.select(rows, 1, self.book)
        self.assertEqual(self.revisit(table), rows[1:])

    def test_round_trip_follows_latest_then_respects_dismissal(self):
        table = self.sample(CSV.replace("live,1,52", "live,1,2"))
        b, = engine.select(self.revisit(table), 1, self.book)
        self.assertEqual(b["status"], "measured")
        self.assertEqual(self.revisit(table), [])
        a, = engine.select(self.revisit(TABLE), 1, self.book)
        self.assertEqual(a["parent"], b["id"])
        self.assertEqual(a["evidence"], self.first["evidence"])
        self.assertNotEqual(a["id"], self.first["id"])
        code, _, err = call("record", a["id"], "--result", "Dropped", "--evidence", "Decision",
                            "--outcome", "dismissed", "--memory", self.book.root)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.revisit(table), [])

    def test_same_means_and_counts_or_unrelated_scope_stay_quiet(self):
        self.assertEqual(self.revisit(TABLE), [])
        lines = CSV.replace("live,1,52", "live,9,52").splitlines()
        reordered = "\n".join([lines[0], *reversed(lines[1:]), "other,4,5,6", "other,1,2,3"])
        self.assertEqual(self.revisit(self.sample(reordered)), [])
        self.assertEqual(self.revisit(self.sample(CHANGED, "other.csv")), [])

    def test_counts_alone_matter(self):
        table = self.sample(CSV.rstrip() + "\nlive,1,53,2\n")
        rows = self.revisit(table)
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertEqual(row["evidence"], row["prior_evidence"])
            self.assertEqual(row["prior_counts"], {"left": 4, "right": 4})
            self.assertEqual(row["counts"], {"left": 5, "right": 4})
            self.assertIn("live had 4", row["steps"][-1]["detail"])

    def test_sub_float_changes_preserve_exact_evidence(self):
        table = self.sample(CSV.replace("live,1,52", "live,1,52.000000000000000001"))
        row, = self.revisit(table)
        self.assertIn("live 53.00000000000000000025 > complete 42", row["evidence"])

    def test_relocate_unique_quote_and_keep_original_if_still_there(self):
        quote = self.first["observation"]
        notes = self.sample("\n" + TEXT + "\n" + self.second["observation"], "pilot.md")
        row, = self.revisit(self.sample(CHANGED), notes)
        self.assertEqual(row["observation"], quote)
        self.assertEqual(row["source"], "pilot.md:5")

    def test_duplicate_quote_on_original_line_and_missing_quote(self):
        quote = self.first["observation"]
        text = TEXT.replace(self.second["observation"], "Removed") + "\n" + quote
        row, = self.revisit(self.sample(CHANGED), self.sample(text, "pilot.md"))
        self.assertEqual(row["source"], "pilot.md:4")

    def test_unavailable_metric_skips_only_that_test(self):
        row, = self.revisit(self.sample(CHANGED.replace("close_s", "new_metric")))
        self.assertEqual(row["parent"], self.second["id"])

    def test_missing_group_does_not_count_as_a_counterexample(self):
        self.assertEqual(self.revisit(self.sample(CHANGED.replace("live,", "other,"))), [])

    def test_invalid_table_fails_even_without_history(self):
        with self.assertRaisesRegex(ValueError, "finite decimal"):
            inquiry.revisit(NOTES, self.sample(CSV.replace("52", "NaN")), [], [])
