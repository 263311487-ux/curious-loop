"""Check opt-in gap instructions, including upgrades of existing project files."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from curious.enable import GAP_END, GAP_START, block, enable, installed


class GapInstructions(TestCase):
    def test_preview_and_install_for_each_host(self):
        for host, name in (("codex", "AGENTS.md"), ("claude", "CLAUDE.md"), ("gemini", "GEMINI.md")):
            with self.subTest(host=host), TemporaryDirectory() as tmp:
                project = Path(tmp).resolve()
                self.assertNotIn(GAP_START, enable(project, host, preview=True))
                preview = enable(project, host, preview=True, gap=True)
                for phrase in ("curiosity_gap", "curious-loop gap", "conditions", "results", "propose",
                               "stop", "already authorized", "feasible"):
                    self.assertIn(phrase, preview)
                self.assertEqual(list(project.iterdir()), [])
                enable(project, host, gap=True)
                target = project / name
                original = target.read_bytes()
                self.assertIn(original.decode(), preview)
                self.assertEqual(installed(original.decode()), {"basic", "gap"})
                self.assertIn("Already enabled", enable(project, host, gap=True))
                self.assertEqual(target.read_bytes(), original)
                self.assertEqual(list(project.iterdir()), [target])

    def test_adding_gap_only_appends_its_own_block_after_backup(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            project = root / "project"
            project.mkdir()
            enable(project, notice=True, drive=True, watch=True)
            target = project / "AGENTS.md"
            original = target.read_bytes()
            extra = block("gap.md", GAP_START, GAP_END)
            preview = enable(project, gap=True, preview=True)
            self.assertTrue(preview.endswith(extra))
            self.assertNotIn(block(), preview)
            with self.assertRaisesRegex(ValueError, "backup-dir"):
                enable(project, gap=True)
            self.assertEqual(target.read_bytes(), original)
            enable(project, gap=True, backup_dir=root)
            saved, = root.glob("AGENTS.md.*.bak")
            self.assertEqual(saved.read_bytes(), original)
            self.assertEqual(target.read_bytes(), original + b"\n\n" + extra.encode())
            self.assertEqual(installed(target.read_text(encoding="utf8")),
                             {"basic", "notice", "drive", "watch", "gap"})
            self.assertIn("Already enabled", enable(project, gap=True, backup_dir=root))
            self.assertEqual(list(root.glob("*.bak")), [saved])

    def test_edited_partial_duplicate_and_orphan_blocks_are_rejected(self):
        extra = block("gap.md", GAP_START, GAP_END)
        for text in (block() + extra.replace("curiosity_gap", "edited"),
                     block() + GAP_START, block() + GAP_END, block() + extra * 2, extra):
            with self.assertRaisesRegex(ValueError, "Review it manually"):
                installed(text)
