"""The optional store remembers only accepted, project-local turns."""

from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from curious import trail_store
from test_cli import call
from test_gap import builds
from test_trail import event


class LocalTrail(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.parent = Path(temp.name).resolve()
        self.memory = self.parent / "private"
        self.memory.mkdir(mode=0o700)
        self.project = self.parent / "project"
        self.project.mkdir(mode=0o700)
        cwd = patch("pathlib.Path.cwd", return_value=self.project)
        cwd.start()
        self.addCleanup(cwd.stop)
        self.first = dict(records=builds())
        self.second = dict(records=[event("a", True, False, True)])
        self.third = dict(records=[event("b", False, True, False)])

    def send(self, turn):
        return trail_store.run(self.memory, StringIO(json.dumps(turn)))

    def show(self):
        return trail_store.run(self.memory, None)

    def test_only_explicit_memory_writes_and_show_is_read_only(self):
        self.assertEqual(self.show()["at"], 0)
        self.assertEqual(list(self.memory.iterdir()), [])
        with patch("sys.stdin", StringIO(json.dumps(self.first))):
            code, out, _ = call("trail", "--memory", self.memory)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["action"], "ask")
        store, = self.memory.iterdir()
        file, = store.iterdir()
        saved = file.read_bytes()
        self.assertEqual(self.send(self.first)["action"], "quiet")
        self.assertEqual(self.send(dict(records=[]))["at"], 1)
        self.assertEqual(self.show(), json.loads(out) | dict(snapshot=True))
        self.assertEqual(self.send(self.second)["action"], "follow")
        self.assertEqual(self.send(self.third)["leader"], "cache")
        self.assertEqual(len(list(store.iterdir())), 3)
        self.assertEqual(file.read_bytes(), saved)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_dismiss_survives_restarts_and_other_projects_are_isolated(self):
        self.send(self.first)
        self.assertEqual(self.send(dict(dismiss="fast"))["action"], "dismissed")
        self.assertEqual(self.send(dict(dismiss="fast"))["at"], 2)
        other = self.parent / "other"
        other.mkdir()
        with patch("pathlib.Path.cwd", return_value=other):
            self.assertEqual(self.show()["records"], 0)
            self.assertEqual(self.send(self.first)["action"], "ask")
        self.assertEqual(self.send(self.second)["action"], "quiet")
        self.assertEqual(self.show()["dismissed"], ["fast"])
        self.assertEqual(self.show()["map"], [])

    def test_bad_update_or_conflicting_id_keeps_history_intact(self):
        self.send(self.first)
        before = self.show()
        for turn in ({"turns": []}, {"dismiss": False}, dict(records=[event("run0", True, False, True)]),
                     dict(records=[event("run0", False, False, 0)])):
            with self.assertRaises(ValueError):
                self.send(turn)
            self.assertEqual(before, self.show())

    def test_size_limit_checked_before_publishing(self):
        self.send(self.first)
        file, = next(self.memory.iterdir()).iterdir()
        with patch("curious.trail.LIMIT", file.stat().st_size + 1):
            with self.assertRaisesRegex(ValueError, "stored history"):
                self.send(self.second)
            self.assertEqual(self.show()["records"], 16)

    def test_partial_batch_retry_is_stored_once(self):
        self.send(self.first)
        state = self.send(dict(records=self.first["records"] + self.second["records"] * 2))
        self.assertEqual(state["records"], 17)
        store, = self.memory.iterdir()
        self.assertEqual(json.loads((store / "002.json").read_text())["turn"], self.second)

    def test_reject_misplaced_data_and_gaps(self):
        self.send(self.first)
        store, = self.memory.iterdir()
        (store / "003.json").write_bytes((store / "001.json").read_bytes())
        with self.assertRaises(OSError):
            self.send(self.second)
        (store / "002.json").write_bytes((store / "001.json").read_bytes())
        with self.assertRaisesRegex(ValueError, "misplaced"):
            self.show()
        (store / "002.json").write_text("[]")
        with self.assertRaisesRegex(ValueError, "Damaged"):
            self.show()

    def test_project_or_linked_storage_rejected(self):
        with self.assertRaises(ValueError):
            trail_store.run(self.project, None)
        self.send(self.first)
        store, = self.memory.iterdir()
        os.link(store / "001.json", self.parent / "linked")
        with self.assertRaises(ValueError):
            self.show()

    @skipUnless(os.name == "posix", "Windows directories inherit ACLs")
    def test_shared_directory_rejected(self):
        self.memory.chmod(0o755)
        with self.assertRaises(ValueError):
            self.show()
