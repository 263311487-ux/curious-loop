"""Run the opt-in project memory across fresh CLI calls with an isolated home."""

import io
import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from test_cli import call


IDEA = {"question": "续订率能到八成吗？", "prediction": "至少 80% 续订。",
        "falsifier": "完整名单里续订人数不足八成。"}


class Thought(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root / "home"
        self.home.mkdir()
        self.project = self.root / "demo"
        self.project.mkdir()
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.project)
        home = patch.object(Path, "home", return_value=self.home)
        home.start()
        self.addCleanup(home.stop)
        self.args = ("enable", ".", "--remember")
        self.file = self.project / "AGENTS.md"

    def ok(self, *args):
        code, out, err = call(*args)
        self.assertEqual(code, 0, err)
        return out

    def show(self):
        return json.loads(self.ok("thought", "show"))

    def keep(self, data=IDEA, ok=True):
        raw = json.dumps(data) if isinstance(data, dict) else data
        with patch("sys.stdin", io.StringIO(raw)):
            if ok:
                return json.loads(self.ok("thought", "keep"))
            self.assertEqual(call("thought", "keep")[0], 2)

    def test_preview_and_basic_do_not_register_a_private_store(self):
        preview = self.ok(*self.args, "--preview")
        self.assertIn("thought show", preview)
        self.assertFalse(self.file.exists())
        self.ok("enable", ".")
        self.assertNotIn("thought show", self.file.read_text(encoding="utf8"))
        self.keep(ok=False)
        self.assertEqual(list(self.home.iterdir()), [])
        original = self.file.read_bytes()
        self.assertEqual(call(*self.args)[0], 2)
        self.assertEqual(list(self.home.iterdir()), [])
        self.ok(*self.args, "--backup-dir", self.root)
        self.assertEqual(next(self.root.glob("*.bak")).read_bytes(), original)
        self.assertTrue(self.file.read_bytes().startswith(original))
        self.assertEqual(self.file.read_text(encoding="utf8").count("thought show"), 1)
        self.ok(*self.args)
        self.ok("enable", ".")
        self.assertEqual(len(list(self.root.glob("*.bak"))), 1)
        self.assertIsNone(self.show())

    def test_one_question_at_a_time_with_stale_close_protection(self):
        self.ok(*self.args, "--host", "claude")
        old = self.keep()
        self.assertEqual(self.show(), {**IDEA, "id": old["id"]})
        self.keep({**IDEA, "question": "Replace?"}, ok=False)
        self.assertEqual(call("thought", "close", "0" * 32)[0], 2)
        self.assertEqual(self.show()["id"], old["id"])
        self.ok("thought", "close", old["id"])
        self.assertIsNone(self.show())
        new = self.keep()
        self.assertNotEqual(old["id"], new["id"])
        self.assertEqual(call("thought", "close", old["id"])[0], 2)
        self.assertEqual(self.show()["id"], new["id"])
        self.assertEqual([p.name for p in self.project.iterdir()], ["CLAUDE.md"])

    def test_copy_needs_its_own_local_opt_in_and_removal_stops_reads(self):
        self.ok(*self.args)
        first = self.keep()
        other = self.root / "copy" / self.project.name
        shutil.copytree(self.project, other)
        os.chdir(other)
        self.assertEqual(call("thought", "show")[0], 2)
        self.keep(ok=False)
        self.ok(*self.args)
        self.assertIsNone(self.show())
        os.chdir(self.project)
        self.assertEqual(self.show()["id"], first["id"])
        (self.project / "AGENTS.override.md").write_bytes(b"custom")
        self.assertEqual(call("thought", "show")[0], 2)
        self.assertEqual(call("thought", "close", first["id"])[0], 2)

    def test_malformed_input_and_damaged_history_stop_safely(self):
        self.ok(*self.args)
        for raw in ["{}", "null", '{"question":"x",' + json.dumps(IDEA)[1:],
                    dict(IDEA, extra="x"), dict(IDEA, question="abc\nxyz"),
                    dict(IDEA, prediction=" "), dict(IDEA, falsifier="a" * 241), "a" * 8193]:
            with self.subTest(raw=str(raw)[:40]):
                self.keep(raw, ok=False)
                self.assertIsNone(self.show())
        self.keep()
        path = Path(self.ok("thought", "path").strip())
        self.assertTrue(path.is_relative_to(self.home))
        entry, = path.glob("*.json")
        with entry.open("a", encoding="utf8") as stream:
            stream.write("bad")
        self.assertEqual(call("thought", "show")[0], 2)
        self.keep(ok=False)

    def test_edited_extension_and_other_projects_are_left_alone(self):
        self.ok(*self.args)
        with self.file.open("a", encoding="utf8") as stream:
            stream.write("\n<!-- curious-loop:remember:start -->")
        before = self.file.read_bytes()
        self.assertEqual(call(*self.args, "--backup-dir", self.root)[0], 2)
        self.assertEqual(self.file.read_bytes(), before)
        self.keep(ok=False)
        self.assertEqual(call("enable", self.root, "--remember")[0], 2)
        self.assertFalse((self.root / "AGENTS.md").exists())

    def test_read_utf8_on_a_legacy_pipe_and_share_only_with_enabled_hosts(self):
        self.ok(*self.args)
        raw = json.dumps(IDEA, ensure_ascii=False).encode("utf-8-sig")
        with patch("sys.stdin", io.TextIOWrapper(io.BytesIO(raw), encoding="ascii")):
            self.ok("thought", "keep")
        self.assertEqual(self.show()["question"], IDEA["question"])
        (self.project / "CLAUDE.md").write_bytes(b"project rules")
        self.ok(*self.args, "--host", "claude", "--backup-dir", self.root)
        (self.project / "AGENTS.override.md").write_bytes(b"custom")
        self.assertEqual(self.show()["question"], IDEA["question"])

    def test_incomplete_or_linked_events_cannot_be_used(self):
        self.ok(*self.args)
        store = Path(self.ok("thought", "path").strip())
        self.keep()
        os.link(store / "000001.json", self.root / "copy")
        self.assertEqual(call("thought", "show")[0], 2)

    def test_concurrent_keep_does_not_replace_the_winner(self):
        from curious import thought
        self.ok(*self.args)
        winner = self.keep()
        with patch.object(thought, "_latest", return_value=(0, None)):
            self.keep(dict(IDEA, question="Another?"), ok=False)
        self.assertEqual(self.show()["id"], winner["id"])

    def test_interrupted_publish_does_not_expose_a_partial_question(self):
        self.ok(*self.args)
        with patch("curious.thought.os.fsync", side_effect=OSError("interrupted write")):
            self.keep(ok=False)
        self.assertIsNone(self.show())
        self.keep()
        self.assertEqual(self.show()["falsifier"], IDEA["falsifier"])

    def test_missing_middle_event_blocks_replacement(self):
        self.ok(*self.args)
        self.keep()
        store = Path(self.ok("thought", "path").strip())
        (store / "000003.json").write_bytes(b"{}")
        self.assertEqual(call("thought", "show")[0], 2)
        self.keep(ok=False)
