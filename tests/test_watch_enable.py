"""Optional event monitoring in the three project instruction formats."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from curious.enable import WATCH_END, WATCH_START, block, enable, installed


class WatchInstructions(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.extra = block("watch.md", WATCH_START, WATCH_END)

    def test_optional_preview_and_idempotent_install_for_each_host(self):
        for host, name in (("codex", "AGENTS.md"), ("claude", "CLAUDE.md"), ("gemini", "GEMINI.md")):
            with self.subTest(host=host):
                project = self.root / host
                project.mkdir()
                self.assertNotIn(WATCH_START, enable(project, host, preview=True))
                preview = enable(project, host, preview=True, watch=True)
                for phrase in ("curiosity_watch", "curious-loop watch", "complete prefix",
                               "(action, at)", "persisted", "not_repeated", "insufficient"):
                    self.assertIn(phrase, preview)
                self.assertEqual(list(project.iterdir()), [])
                enable(project, host, watch=True)
                target = project / name
                original = target.read_bytes()
                self.assertIn(original.decode(), preview)
                self.assertEqual(installed(original.decode()), {"basic", "watch"})
                self.assertIn("Already enabled", enable(project, host, watch=True))
                self.assertEqual(target.read_bytes(), original)
                self.assertEqual(list(project.iterdir()), [target])

    def test_append_preserves_old_blocks_and_verifies_external_backup(self):
        project = self.root / "project"
        project.mkdir()
        target = project / "AGENTS.md"
        enable(project, notice=True, drive=True)
        original = target.read_bytes()
        self.assertEqual(installed(original.decode()), {"basic", "notice", "drive"})
        preview = enable(project, watch=True, preview=True)
        self.assertTrue(preview.endswith(self.extra))
        self.assertNotIn(block(), preview)
        with self.assertRaisesRegex(ValueError, "backup-dir"):
            enable(project, watch=True)
        self.assertEqual(target.read_bytes(), original)
        enable(project, watch=True, backup_dir=self.root)
        saved, = self.root.glob("AGENTS.md.*.bak")
        self.assertEqual(saved.read_bytes(), original)
        combined = target.read_bytes()
        self.assertEqual(combined, original + b"\n\n" + self.extra.encode())
        self.assertEqual(installed(combined.decode()), {"basic", "notice", "drive", "watch"})
        enable(project, drive=True, notice=True, watch=True, backup_dir=self.root)
        self.assertEqual(target.read_bytes(), combined)
        self.assertEqual(list(self.root.glob("*.bak")), [saved])

    def test_rejects_edited_partial_duplicate_or_orphan_blocks(self):
        cases = (block() + self.extra.replace("curiosity_watch", "edited"),
                 block() + WATCH_START, block() + WATCH_END, block() + self.extra * 2, self.extra)
        for index, text in enumerate(cases):
            with self.subTest(case=index):
                project = self.root / str(index)
                project.mkdir()
                target = project / "AGENTS.md"
                target.write_bytes(text.encode())
                with self.assertRaisesRegex(ValueError, "Review it manually"):
                    enable(project, watch=True, backup_dir=self.root)
                self.assertEqual(target.read_bytes(), text.encode())
        self.assertEqual(list(self.root.glob("*.bak")), [])
