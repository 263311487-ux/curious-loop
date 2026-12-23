"""Resume a pending question without replaying old notifications."""

from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from curious import resume, resume_store, trail_store
from test_cli import call
from test_gap import builds


class LocalResume(TestCase):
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
        self.turns = resume.simulated("reverse")

    def send(self, turn):
        return resume_store.run(self.memory, StringIO(json.dumps(turn)))

    def show(self):
        return resume_store.run(self.memory, None)

    def test_snapshot_and_retries_suppress_notifications_but_keep_pending(self):
        self.assertEqual(self.show()["seen"], 0)
        self.assertEqual(self.send(dict(events=[]))["updates"], [])
        self.assertEqual(list(self.memory.iterdir()), [])
        for turn in self.turns[:3]:
            with patch("sys.stdin", StringIO(json.dumps(turn))):
                code, out, err = call("resume", "--memory", self.memory)
            self.assertEqual((code, err), (0, ""))
        result = json.loads(out)
        ask, = result["updates"]
        self.assertEqual((ask["at"], ask["target"]), (192, "on_time"))
        self.assertEqual(result["pending"], ask)
        quiet = result | dict(updates=[])
        self.assertEqual(self.send(self.turns[2]), quiet)
        code, out, err = call("resume", "--memory", self.memory, "--show")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(json.loads(out), quiet | dict(snapshot=True))
        store, = self.memory.iterdir()
        self.assertEqual(len(list(store.iterdir())), 3)
        review, = self.send(self.turns[3])["updates"]
        self.assertEqual((review["asked_at"], review["verdict"]), (192, "supported"))
        self.assertIsNone(self.show()["pending"])
        self.assertEqual(self.show()["updates"], [])
        self.assertEqual(list(self.project.iterdir()), [])

    def test_dismissal_survives_restarts_and_is_private_to_this_project(self):
        for turn in self.turns[:3]:
            self.send(turn)
        dismiss = dict(dismiss="on_time")
        closed = self.send(dismiss)
        self.assertEqual(closed["updates"][0]["action"], "dismissed")
        self.assertIsNone(closed["pending"])
        self.assertEqual(self.send(dismiss), closed | dict(updates=[]))
        for turn in self.turns[3:]:
            self.assertEqual(self.send(turn)["updates"], [])
        store, = self.memory.iterdir()
        self.assertTrue(store.name.startswith("resume-"))
        self.assertEqual(len(list(store.iterdir())), len(self.turns) + 1)
        other = self.parent / "other"
        other.mkdir()
        with patch("pathlib.Path.cwd", return_value=other):
            self.assertEqual(self.show()["seen"], 0)
            updates = [row for turn in self.turns for row in self.send(turn)["updates"]]
            self.assertEqual([row["at"] for row in updates], [192, 256, 384, 448])
        self.assertEqual(self.show()["dismissed"], ["on_time"])
        trail_store.run(self.memory, StringIO(json.dumps(dict(records=builds()))))
        self.assertEqual(self.show()["dismissed"], ["on_time"])
        self.assertEqual(len(list(self.memory.iterdir())), 3)

    def test_only_fresh_events_are_committed_and_conflicts_abort_the_whole_turn(self):
        first, second, third = self.turns[:3]
        self.send(first)
        rows = first["events"] + second["events"] * 2
        state = self.send(dict(events=rows))
        self.assertEqual(state["seen"], 128)
        store, = self.memory.iterdir()
        self.assertEqual(json.loads((store / "002.json").read_bytes())["turn"], second)
        row = first["events"][0]
        flag = next(iter(row["facts"]))
        for value in (not row["facts"][flag], int(row["facts"][flag])):
            bad = row | dict(facts=row["facts"] | {flag: value})
            with self.assertRaises(ValueError):
                self.send(dict(events=third["events"] + [bad]))
        with self.assertRaises(ValueError):
            resume_store.run(self.memory, StringIO('{"events": [], "events": []}'))
        self.assertEqual(self.show(), state | dict(snapshot=True, updates=[]))
        self.assertEqual(len(list(store.iterdir())), 2)

    def test_last_turn_finishes_the_review_and_retries_never_reissue_it(self):
        first = self.turns[0]["events"]
        for row in first[:60]:
            self.send(dict(events=[row]))
        self.send(dict(events=first[60:]))
        self.send(self.turns[1])
        ask, = self.send(self.turns[2])["updates"]
        self.assertEqual(ask["at"], 192)
        with self.assertRaises(ValueError):
            self.send(dict(events=self.turns[3]["events"][:-1]))
        self.assertEqual(self.show()["pending"], ask)
        final = dict(events=[event for turn in self.turns[3:] for event in turn["events"]])
        result = self.send(final)
        self.assertEqual(result["status"], "complete")
        self.assertIsNone(result["pending"])
        review, = result["updates"]
        self.assertEqual((review["action"], review["at"]), ("review", 256))
        self.assertEqual(self.send(final), result | dict(updates=[]))
        with self.assertRaises(ValueError):
            self.send(dict(dismiss="on_time"))
        self.assertEqual(self.show(), result | dict(updates=[], snapshot=True))
        self.assertEqual(len(list(next(self.memory.iterdir()).iterdir())), 64)

    def test_size_includes_metadata_and_newline_on_read_and_write(self):
        self.assertEqual(resume_store.LIMIT, 4 * 1024 * 1024)
        first = dict(events=[dict(id="one", facts=dict(flag=True))])
        second = dict(events=[dict(id="two", facts=dict(flag=True))])
        self.send(first)
        path = next(self.memory.iterdir()) / "001.json"
        n = path.stat().st_size
        with patch.object(resume_store, "LIMIT", 2 * n - 1):
            with self.assertRaisesRegex(ValueError, "stored history"):
                self.send(second)
            self.assertEqual(self.show()["seen"], 1)
        with patch.object(resume_store, "LIMIT", n - 1):
            with self.assertRaises(ValueError):
                self.show()
        with patch.object(resume_store, "LIMIT", 2 * n):
            self.assertEqual(self.send(second)["seen"], 2)

    def test_misplaced_or_invalid_history_blocks_further_writes(self):
        self.send(self.turns[0])
        store, = self.memory.iterdir()
        (store / "002.json").write_bytes((store / "001.json").read_bytes())
        with self.assertRaisesRegex(ValueError, "misplaced"):
            self.send(self.turns[1])
        self.assertFalse((store / "003.json").exists())

    def test_reject_project_storage_and_links(self):
        inside = self.project / "private"
        inside.mkdir(mode=0o700)
        for directory in (self.project, inside, self.parent):
            with self.assertRaises(ValueError):
                resume_store.run(directory, None)
        self.send(self.turns[0])
        store, = self.memory.iterdir()
        os.link(store / "001.json", self.parent / "linked")
        with self.assertRaises(ValueError):
            self.show()

    @skipUnless(os.name == "posix", "POSIX symlink and permission checks")
    def test_private_directory_cannot_be_shared_or_symlinked(self):
        alias = self.parent / "alias"
        alias.symlink_to(self.memory, target_is_directory=True)
        with self.assertRaises(ValueError):
            resume_store.run(alias, None)
        self.memory.chmod(0o755)
        with self.assertRaises(ValueError):
            self.show()

    def test_interrupted_or_concurrent_publication_preserves_committed_data(self):
        self.send(self.turns[0])
        before = self.show()
        with patch("curious.thought.os.fsync", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                self.send(self.turns[1])
        with patch.object(trail_store, "_load", return_value=([], 0)):
            with self.assertRaises(ValueError):
                self.send(self.turns[1])
        self.assertEqual(self.show(), before)
        self.assertEqual(self.send(self.turns[1])["seen"], 128)
