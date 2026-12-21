from pathlib import Path
from tempfile import TemporaryDirectory
import json
from unittest import TestCase

from test_cli import call


class TestInterest(TestCase):
    def test_move_to_another_pair_then_stop(self):
        with TemporaryDirectory() as directory:
            args = ("run", "--notes", "examples/connections.zh.md", "--wander",
                    "--memory", directory, "--json")
            a, = json.loads(call(*args)[1])
            b, = json.loads(call(*args)[1])
            c, = json.loads(call(*args)[1])
            self.assertEqual([a["kind"], b["kind"], c["kind"]],
                             ["connection", "connection", "question"])
            self.assertNotEqual(a["question"], b["question"])
            self.assertEqual(json.loads(call(*args)[1]), [])

    def test_dismissed_analogy_cedes_to_a_question(self):
        with TemporaryDirectory() as directory:
            args = ("run", "--notes", "examples/connections.zh.md", "--wander",
                    "--memory", directory, "--json")
            a, = json.loads(call(*args)[1])
            code, _, err = call("record", a["id"], "--memory", directory, "--result", "Too broad",
                                "--evidence", "notes", "--outcome", "dismissed")
            self.assertEqual(code, 0, err)
            b, = json.loads(call(*args)[1])
            self.assertEqual(b["kind"], "question")
            c, = json.loads(call(*args)[1])
            self.assertEqual(c["kind"], "connection")
            self.assertEqual(len(list(Path(directory).glob("*.lead.json"))), 3)
