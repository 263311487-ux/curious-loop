"""Optional question discovery in project instructions, without invoking a model."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from curious import thought
from curious.enable import NOTICE_END, NOTICE_START, block, enable, installed


class NoticeInstructions(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root / "home"
        self.home.mkdir()
        home = patch.object(Path, "home", return_value=self.home)
        home.start()
        self.addCleanup(home.stop)

    def test_preview_and_install_for_each_host(self):
        for host, filename in (("codex", "AGENTS.md"), ("claude", "CLAUDE.md"), ("gemini", "GEMINI.md")):
            with self.subTest(host=host):
                project = self.root / host
                project.mkdir()
                self.assertNotIn(NOTICE_START, enable(project, host, preview=True))
                preview = enable(project, host, notice=True, preview=True)
                for word in ("curiosity_notice", "curious-loop notice", "holdout"):
                    self.assertIn(word, preview)
                self.assertEqual(list(project.iterdir()), [])
                enable(project, host, notice=True)
                target = project / filename
                body = target.read_text(encoding="utf8")
                self.assertIn(body, preview)
                self.assertEqual(installed(body), {"basic", "notice"})
                self.assertEqual(list(project.iterdir()), [target])
                self.assertEqual(list(self.home.iterdir()), [])

    def test_append_to_memory_and_drive_once_with_backup(self):
        project = self.root / "project"
        project.mkdir()
        target = project / "AGENTS.md"
        enable(project, remember=True, drive=True)
        original = target.read_bytes()
        self.assertEqual(installed(original.decode()), {"basic", "remember", "drive"})
        options = dict(remember=True, drive=True, notice=True)
        preview = enable(project, preview=True, **options)
        self.assertIn("Local notebook", preview)
        self.assertEqual(installed(block() + preview), {"basic", "notice"})
        with self.assertRaisesRegex(ValueError, "backup-dir"):
            enable(project, **options)
        self.assertEqual(target.read_bytes(), original)
        enable(project, backup_dir=self.root, **options)
        saved, = self.root.glob("*.bak")
        self.assertEqual(saved.read_bytes(), original)
        combined = target.read_bytes()
        self.assertTrue(combined.startswith(original))
        self.assertEqual(installed(combined.decode()), {"basic", "remember", "drive", "notice"})
        self.assertIn("Local notebook", enable(project, **options))
        enable(project, notice=True)
        self.assertEqual(target.read_bytes(), combined)
        self.assertEqual(thought._active(project), thought.location(project))

    def test_edited_partial_duplicate_and_orphan_notice_blocks_are_preserved(self):
        extra = block("notice.md", NOTICE_START, NOTICE_END)
        cases = (block() + extra.replace("curiosity_notice", "edited"),
                 block() + NOTICE_START, block() + NOTICE_END, block() + extra + extra, extra)
        for index, case in enumerate(cases):
            with self.subTest(case=index):
                project = self.root / str(index)
                project.mkdir()
                target = project / "AGENTS.md"
                target.write_bytes(case.encode())
                with self.assertRaisesRegex(ValueError, "Review it manually"):
                    enable(project, notice=True, backup_dir=self.root)
                self.assertEqual(target.read_bytes(), case.encode())
        self.assertEqual(list(self.root.glob("*.bak")), [])
