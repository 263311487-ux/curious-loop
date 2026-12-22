"""Black-box replay and simulated local model rounds. No network required."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from test_cli import call
from curious import engine

PILOT = ("investigate", "--notes", "examples/pilot.md", "--table", "examples/pilot.csv")
P1 = "examples/pilot.proposal.json"
P2 = "examples/pilot.followup.json"
FIRST, SECOND = (Path(p).read_text(encoding="utf8") for p in (P1, P2))
REPLAY = ("--proposal", P1, "--proposal", P2)


class Inquiry(TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = Path(d.name) / "book"
        self.memory = ("--memory", self.home)

    def fetch(self, *args):
        code, out, err = call(*args, "--json")
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def test_two_rounds_and_stop(self):
        rows = self.fetch(*PILOT, *REPLAY, *self.memory)
        self.assertEqual([r["status"] for r in rows], ["counterexample", "measured"])
        self.assertEqual(rows[1]["parent"], rows[0]["id"])
        self.assertIn("53 > complete 42", rows[0]["evidence"])
        self.assertIn("live 2 > complete 0.5", rows[1]["evidence"])
        self.assertEqual(self.fetch(*PILOT, *REPLAY, *self.memory), [])
        self.assertEqual(self.fetch("history", *self.memory)["leads"], rows)

    def test_resume_replay(self):
        a, = self.fetch(*PILOT, *REPLAY[:2], *self.memory)
        b, = self.fetch(*PILOT, *REPLAY, *self.memory)
        self.assertEqual(b["parent"], a["id"])

    def test_model_gets_schema_and_feedback_only(self):
        with patch("curious.ollama.propose", side_effect=[FIRST, SECOND, "{}"]) as model:
            rows = self.fetch(*PILOT, "--ollama", "local", "--rounds", 3)
        self.assertEqual(len(rows), 2)
        self.assertEqual(model.call_count, 3)
        for i, gen in enumerate(model.call_args_list):
            data = json.loads(gen.args[0].split("\nData: ")[1])
            self.assertEqual(data["schema"]["rows"], 8)
            self.assertEqual(data["schema"]["groups"], ["complete", "live"])
            self.assertEqual(len(data["previous"]), i)
            for hint in data["previous"]:
                self.assertEqual(set(hint), {"question", "status", "test", "feedback"})
            self.assertNotIn("live,1,52", gen.args[0])
            self.assertNotIn("53 > complete", gen.args[0])
        self.assertEqual(data["previous"][0]["status"], "counterexample")

    def test_note_follow_up_depends_on_the_current_prediction(self):
        first = json.loads(Path("examples/garden.proposal.json").read_text(encoding="utf8"))
        opposite = dict(first, prediction="Recovery is faster after a higher peak.",
                        falsifier="Recovery takes at least as long after a higher peak.")
        for item in (first, opposite):
            with self.subTest(prediction=item["prediction"]), patch(
                "curious.ollama.propose", side_effect=[json.dumps(item), "{}"]
            ) as model:
                row, = self.fetch("investigate", "--notes", "examples/garden.md",
                                  "--ollama", "local", "--rounds", 3)
                self.assertEqual(row["status"], "open")
                self.assertEqual(model.call_count, 2)
                prompt = model.call_args_list[1].args[0]
                hint, = json.loads(prompt.split("\nData: ")[1])["previous"]
                self.assertEqual(hint, {"question": item["question"], "status": "open",
                                        "test": None, "feedback": "unrated",
                                        "prediction": item["prediction"], "falsifier": item["falsifier"]})
                self.assertIn("cheapest observation", prompt)
                self.assertNotIn(item["next"], prompt)

    def test_note_history_stays_minimal_during_a_new_batch(self):
        args = ("investigate", "--notes", "examples/garden.md", *self.memory)
        old, = self.fetch(*args, "--proposal", "examples/garden.proposal.json")
        fresh = dict(question="Does a longer cooldown reduce retries?", line=2,
                     quote="A longer cooldown keeps bursts of requests apart.",
                     prediction="Retries fall.", falsifier="Retries stay flat or rise.",
                     next="Compare retries at the same traffic level.")
        with patch("curious.ollama.propose", side_effect=[json.dumps(fresh), "{}"]) as model:
            self.fetch(*args, "--ollama", "local", "--rounds", 2)
        for call in model.call_args_list:
            prompt = call.args[0]
            history = json.loads(prompt.split("\nData: ")[1])["previous"]
            self.assertEqual(set(history[0]), {"question", "status", "test", "feedback"})
            self.assertNotIn(old["prediction"], prompt)
            self.assertNotIn(old["falsifier"], prompt)
        self.assertEqual(history[1]["prediction"], fresh["prediction"])
        self.assertEqual(history[1]["falsifier"], fresh["falsifier"])

    def test_prompt_no_writes_or_model(self):
        with patch("curious.ollama.propose") as send:
            code, out, _ = call(*PILOT, "--prompt", *self.memory)
        self.assertEqual(code, 0)
        self.assertFalse(self.home.exists())
        self.assertIn("close_s", out)
        send.assert_not_called()

    def test_refuse_mislabeled_table(self):
        with patch("curious.ollama.propose") as model:
            code, _, _ = call("investigate", "--notes", "examples/pilot.csv",
                              "--table", "examples/pilot.csv", "--ollama", "local")
            self.assertEqual(code, 2)
            model.assert_not_called()

    def test_supplied_question_is_open(self):
        row, = self.fetch("investigate", "--notes", "examples/garden.md",
                          "--proposal", "examples/garden.proposal.json")
        self.assertEqual(row["status"], "open")
        self.assertIn("Unverified", row["evidence"])

    def test_reject_spurious_or_unsupported_claims(self):
        good = json.loads(FIRST)
        for patch_item in ({"line": True}, {"line": 2}, {"quote": "Fake quote"},
                           {"line": -1}, {"quote": ""}, {"status": "measured"},
                           {"evidence": "invented"}, {"question": "bad\nline"},
                           {"test": {**good["test"], "metric": "nonexistent"}},
                           {"test": {**good["test"], "code": "anything"}}):
            with self.subTest(patch_item=patch_item), patch(
                "curious.ollama.propose", return_value=json.dumps({**good, **patch_item})
            ):
                code, _, err = call(*PILOT, "--ollama", "local", *self.memory)
                self.assertEqual(code, 2, err)
        self.assertEqual(list(self.home.glob("*.json")), [])

    def test_bad_rounds_abort_without_losing_first_lead(self):
        for bad in ["not json", '{"line": 1,"line": 2}', "[]" , "x" * 20000]:
            with patch("curious.ollama.propose", side_effect=[FIRST, bad]):
                self.assertEqual(call(*PILOT, "--ollama", "local", "--rounds", 2, *self.memory)[0], 2)
        self.assertEqual(list(self.home.glob("*.json")), [])
        with patch("curious.ollama.propose") as send:
            self.assertEqual(call(*PILOT, "--ollama", "local", "--rounds", 4)[0], 2)
            send.assert_not_called()

    def test_rewording_and_flipping_cannot_game_the_result(self):
        copy = json.loads(FIRST)
        copy["question"] = "What about the pilot?"
        copy["test"]["relation"] = "gt"
        with patch("curious.ollama.propose", side_effect=[FIRST, json.dumps(copy)]) as model:
            rows = self.fetch(*PILOT, "--ollama", "local", "--rounds", 3)
        self.assertEqual(len(rows), 1)
        self.assertEqual(model.call_count, 2)

    def test_updated_holdout_retains_history(self):
        args = (*PILOT, *REPLAY[:2], *self.memory)
        original = engine.read
        a, = self.fetch(*args)
        def fresh(path):
            text = original(path)
            return text.replace("live,1,52", "live,1,2") if path.suffix == ".csv" else text
        with patch("curious.engine.read", side_effect=fresh):
            b, = self.fetch(*args)
            self.assertEqual(b["status"], "measured")
            self.assertEqual(b["parent"], a["id"])
        c, = self.fetch(*args)
        self.assertEqual(c["parent"], b["id"])
        self.assertEqual(c["status"], "counterexample")
        self.assertNotEqual(a["id"], c["id"])
