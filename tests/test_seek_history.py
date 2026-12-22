"""Persist a decision, freeze its tie rule and report only new evidence."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from curious import engine, holdout, seek
from test_cli import call


CASE = json.loads(Path("curious/data/seek.json").read_text(encoding="utf8"))["en"]
NOTE = Path("examples/pilot.md")
TABLE = Path("examples/pilot.csv")
INPUTS = ("--notes", NOTE, "--table", TABLE)
SAVED = ("--proposal", "examples/pilot.hypotheses.json")


class SeekHistory(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.book = self.root / "book"

    def fetch(self, command, *args):
        code, out, err = call(command, *args, "--memory", self.book, "--json")
        self.assertEqual((code, err), (0, ""), err)
        return json.loads(out) if out else None

    def update(self, csv, note=None):
        read = engine.read
        changes = {TABLE: csv, NOTE: note if note is not None else CASE["notes"]}
        return patch("curious.engine.read", side_effect=lambda p: changes[p] if p in changes else read(p))

    def vote(self, row, outcome, *extra):
        self.fetch("record", row["id"], "--result", "Test input", "--evidence", "Example",
                   "--outcome", outcome, *extra)

    def test_fixture_sources_and_same_rank_across_unseen_values(self):
        self.assertEqual(CASE["notes"], NOTE.read_text(encoding="utf8"))
        for key, name in (("csv", "pilot.csv"), ("alternative", "revised/pilot.csv"),
                          ("unexpected", "unexpected/pilot.csv")):
            self.assertEqual(CASE[key], Path("examples", name).read_text(encoding="utf8"))
            data = holdout.Table(CASE[key])
            with patch("curious.seek._measure", side_effect=AssertionError("Premature measurement")):
                preview = seek.plan(CASE["proposal"], data, budget=0)
            self.assertEqual(preview["nextChoices"][0], {"metric": "close_s", "score": 5})
            self.assertEqual(preview["nextChoices"][-1], {"metric": "first_text_s", "score": 0})

    def test_preference_controls_only_ties_and_is_frozen_on_recheck(self):
        seed, = self.fetch("investigate", *INPUTS, "--proposal", "examples/pilot.followup.json")
        self.vote(seed, "useful")
        first, = self.fetch("seek", *INPUTS, *SAVED)
        self.assertEqual(first["first_metric"], "corrections")
        self.assertEqual(first["remaining"], [3])
        self.vote(first, "useful")
        profile, = self.fetch("interests")
        self.assertEqual((profile["topic"], profile["useful"]), ("corrections", 2))
        self.assertEqual(self.fetch("seek", *INPUTS, "--recheck"), [])
        with self.update(CASE["alternative"]), patch("curious.seek.interests.profile",
                                                     side_effect=AssertionError("Changed preferences")):
            next_row, = self.fetch("seek", *INPUTS, "--recheck")
        self.assertEqual(next_row["first_metric"], first["first_metric"])
        self.assertEqual(next_row["remaining"], [1])
        override, = self.fetch("seek", *INPUTS, *SAVED, "--prefer", "first_text_s")
        self.assertEqual(override["first_metric"], "close_s")
        self.assertNotIn("first_text_s", [s["metric"] for s in override["plan"]["steps"]])

    def test_pulse_reports_changed_candidate_then_suppresses_stale_follow_up(self):
        first, = self.fetch("seek", *INPUTS, *SAVED)
        self.vote(first, "unclear", "--follow-up", "Old follow-up?")
        with self.update(CASE["alternative"], "\n" + CASE["notes"]), patch("curious.ollama.propose") as model:
            event = self.fetch("pulse", *INPUTS, "--explain")
            self.assertIn("changed which hypotheses", event["reason"])
            second = event["receipt"]
            self.assertEqual(second["source"], "pilot.md:5")
            self.assertEqual(second["parent"], first["id"])
            self.assertEqual(first["status"], second["status"])
            self.assertEqual(second["remaining"], [1])
            self.assertEqual(second["prior_remaining"], [3])
            self.assertIn("live 53", second["prior_evidence"])
            self.assertIsNone(self.fetch("pulse", *INPUTS))
            self.assertEqual(self.fetch("run"), [])
            model.assert_not_called()
        last, = self.fetch("seek", *INPUTS, "--recheck")
        self.assertEqual(last["parent"], second["id"])
        self.assertEqual(last["remaining"], first["remaining"])
        self.assertNotEqual(last["id"], first["id"])

    def test_audit_follows_its_saved_scope_and_dismissal(self):
        early, = self.fetch("seek", *INPUTS, *SAVED)
        with self.update(CASE["unexpected"]):
            self.assertIsNone(self.fetch("pulse", *INPUTS))
        full, = self.fetch("seek", *INPUTS, *SAVED, "--audit")
        self.assertEqual(full["parent"], early["id"])
        self.assertEqual(full["status"], "measured")
        self.assertEqual(self.fetch("seek", *INPUTS, *SAVED, "--audit"), [])
        with self.update(CASE["unexpected"]):
            new = self.fetch("pulse", *INPUTS)["receipt"]
            self.assertEqual(new["plan"], full["plan"])
            self.assertEqual(new["remaining"], [])
            self.assertEqual(new["status"], "counterexample")
            self.assertEqual(len(new["audit"]["steps"]), 2)
        self.vote(new, "dismissed")
        self.assertEqual(self.fetch("seek", *INPUTS, "--recheck"), [])
        self.assertEqual(self.fetch("seek", *INPUTS, *SAVED, "--audit"), [])
        self.assertIsNone(self.fetch("pulse", *INPUTS))

    def test_replaying_without_flags_preserves_audit_for_pulse(self):
        full, = self.fetch("seek", *INPUTS, *SAVED, "--audit")
        self.assertEqual(self.fetch("seek", *INPUTS, *SAVED), [])
        with self.update(CASE["unexpected"]):
            revised = self.fetch("pulse", *INPUTS)["receipt"]
        self.assertEqual(revised["parent"], full["id"])
        self.assertEqual(revised["status"], "counterexample")
        self.assertEqual(len(revised["audit"]["steps"]), 2)

    def test_replay_overrides_only_the_requested_setting(self):
        early, = self.fetch("seek", *INPUTS, *SAVED, "--budget", 1, "--prefer", "corrections")
        self.assertEqual(early["plan"]["stop"], "budget")
        self.assertEqual(self.fetch("seek", *INPUTS, *SAVED), [])
        full, = self.fetch("seek", *INPUTS, *SAVED, "--audit")
        self.assertEqual(full["plan"], early["plan"])
        self.assertEqual(full["budget"], 1)
        longer, = self.fetch("seek", *INPUTS, *SAVED, "--budget", 2)
        self.assertEqual(longer["budget"], 2)
        self.assertEqual(longer["tie_order"], early["tie_order"])
        self.assertEqual(len(longer["audit"]["steps"]), 1)
        preferred, = self.fetch("seek", *INPUTS, *SAVED, "--prefer", "close_s")
        self.assertEqual(preferred["budget"], 2)
        self.assertEqual(preferred["first_metric"], "close_s")
        self.assertEqual(len(preferred["audit"]["steps"]), 2)
        self.assertEqual(self.fetch("seek", *INPUTS, *SAVED), [])

    def test_later_feedback_only_changes_new_proposals(self):
        old, = self.fetch("seek", *INPUTS, *SAVED)
        self.assertEqual(old["first_metric"], "close_s")
        seed, = self.fetch("investigate", *INPUTS, "--proposal", "examples/pilot.followup.json")
        self.vote(seed, "useful")
        self.assertEqual(self.fetch("seek", *INPUTS, *SAVED), [])
        with patch("curious.ollama.propose", return_value=json.dumps(CASE["proposal"])):
            self.assertEqual(self.fetch("seek", *INPUTS, "--ollama", "local"), [])
        changed = dict(CASE["proposal"], question="Does rework offset the early start?")
        with patch("curious.ollama.propose", return_value=json.dumps(changed)):
            fresh, = self.fetch("seek", *INPUTS, "--ollama", "local")
        self.assertEqual(fresh["first_metric"], "corrections")
        self.assertNotIn("parent", fresh)

    def test_moved_files_invalid_quotes_and_reordered_headers(self):
        self.fetch("seek", *INPUTS, *SAVED, "--audit")
        for name in (NOTE, TABLE):
            (self.root / name.name).write_bytes(name.read_bytes())
        other = ("--notes", self.root / NOTE.name, "--table", self.root / TABLE.name)
        with self.update(CASE["alternative"]):
            other_row, = self.fetch("seek", *other, *SAVED)
        self.assertNotIn("parent", other_row)
        self.assertNotIn(self.root.name, json.dumps(other_row))
        for note in ("Deleted", "\n" + CASE["notes"] * 2):
            with self.update(CASE["alternative"], note):
                self.assertEqual(self.fetch("seek", *INPUTS, "--recheck"), [])
        reordered = "\n".join(",".join(reversed(row.split(","))) for row in CASE["csv"].splitlines())
        with self.update(reordered):
            self.assertEqual(self.fetch("seek", *INPUTS, "--recheck"), [])
        with self.update(CASE["csv"].replace("live,1,52", "live,1,56")):
            change = self.fetch("pulse", *INPUTS, "--explain")
            self.assertIn("mean", change["reason"])
            self.assertEqual(change["receipt"]["plan"]["steps"][0]["leftMean"], "54")

    def test_saved_policy_cannot_be_changed_in_recheck_mode(self):
        code = call("seek", *INPUTS, "--recheck", "--memory", self.book)[0]
        self.assertEqual(code, 2)
        self.assertFalse(self.book.exists())
        self.fetch("seek", *INPUTS, *SAVED, "--budget", 1)
        for flag in (("--budget", 3), ("--audit",), ("--prefer", "corrections")):
            self.assertEqual(call("seek", *INPUTS, "--recheck", "--memory", self.book, *flag)[0], 2)
        with self.update(CASE["alternative"]):
            row, = self.fetch("seek", *INPUTS, "--recheck")
        self.assertEqual(row["plan"]["stop"], "budget")
        self.assertEqual(row["remaining"], [0, 1])
        self.assertIn("corrections", row["next"])

    def test_ambiguous_predictions_and_strict_proposal_schema(self):
        base = CASE["proposal"]
        data = holdout.Table(CASE["csv"])
        lines = CASE["notes"].splitlines()
        a, b = base["hypotheses"][:2]
        duplicate = dict(b, prediction=a["prediction"])
        same = dict(base, hypotheses=[a, duplicate])
        proposal = seek.parse(json.dumps(same), lines, data.schema())
        self.assertEqual(seek.plan(proposal, data)["stop"], "indistinguishable")
        bad = [dict(base, line=True), dict(base, line=4.0), dict(base, quote="are"), dict(base, question="\n"),
               dict(base, left=[]), dict(base, left=base["right"]), dict(base, right="unknown")]
        for h in ([a], [a] * 7, [b, dict(a, name=b["name"].upper())], [None, b], [dict(a, prediction={}), b],
                  [dict(a, result=1), b], [dict(a, prediction=dict(a["prediction"], corrections="ge")), b]):
            bad.append(dict(base, hypotheses=h))
        raw = json.dumps(base)
        for text in [*(json.dumps(obj) for obj in bad), " " * 16384 + "{}",
                     raw.replace('"close_s":', '"close_s":"lt","close_s":', 1)]:
            with self.subTest(text=text[:75]), self.assertRaises(ValueError):
                seek.parse(text, lines, data.schema())
