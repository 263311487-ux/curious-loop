"""Check the optional replay routine in new and existing project instructions."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from curious.enable import TRAIL_END, TRAIL_START, block, enable, installed
from test_cli import call


class TrailInstructions(TestCase):
    def test_preview_and_install_for_each_host(self):
        for host, name in (("codex", "AGENTS.md"), ("claude", "CLAUDE.md"), ("gemini", "GEMINI.md")):
            with self.subTest(host=host), TemporaryDirectory() as tmp:
                project = Path(tmp).resolve()
                self.assertNotIn(TRAIL_START, enable(project, host, preview=True))
                preview = enable(project, host, trail=True, preview=True)
                self.assertEqual(call("enable", project, "--host", host, "--trail", "--preview"),
                                 (0, preview + "\n", ""))
                for phrase in ("curiosity_trail", "curious-loop trail", "turns", "records", "dismiss",
                               "ask", "follow", "review", "quiet", "dismissed", "`at`", "store no history",
                               "authorized", "personal or sensitive data", "run or request experiments"):
                    self.assertIn(phrase, preview)
                self.assertEqual(list(project.iterdir()), [])
                enable(project, host, trail=True)
                target = project / name
                original = target.read_bytes()
                self.assertIn(original.decode(), preview)
                self.assertEqual(installed(original.decode()), {"basic", "trail"})
                self.assertIn("Already enabled", enable(project, host, trail=True))
                self.assertEqual(target.read_bytes(), original)
                self.assertEqual(list(project.iterdir()), [target])

    def test_add_trail_to_existing_routines_with_verified_backup(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            project = root / "project"
            project.mkdir()
            enable(project, notice=True, drive=True, watch=True, gap=True)
            target = project / "AGENTS.md"
            original = target.read_bytes()
            extra = block("trail.md", TRAIL_START, TRAIL_END)
            preview = enable(project, trail=True, preview=True)
            self.assertTrue(preview.endswith(extra))
            self.assertNotIn(block(), preview)
            with self.assertRaisesRegex(ValueError, "backup-dir"):
                enable(project, trail=True)
            self.assertEqual(target.read_bytes(), original)
            enable(project, trail=True, backup_dir=root)
            saved, = root.glob("AGENTS.md.*.bak")
            self.assertEqual(saved.read_bytes(), original)
            self.assertEqual(target.read_bytes(), original + b"\n\n" + extra.encode())
            self.assertEqual(installed(target.read_text(encoding="utf8")),
                             {"basic", "notice", "drive", "watch", "gap", "trail"})
            self.assertIn("Already enabled", enable(project, trail=True, backup_dir=root))
            self.assertEqual(list(root.glob("*.bak")), [saved])

    def test_edited_partial_duplicate_and_orphan_blocks_are_rejected(self):
        extra = block("trail.md", TRAIL_START, TRAIL_END)
        for text in (block() + extra.replace("curiosity_trail", "edited"),
                     block() + TRAIL_START, block() + TRAIL_END, block() + extra * 2, extra):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "Review it manually"):
                installed(text)
