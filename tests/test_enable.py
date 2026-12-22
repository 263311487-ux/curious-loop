"""Exercise project instruction installation through the public CLI."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from test_cli import call


START = "<!-- curious-loop:start -->"
END = "<!-- curious-loop:end -->"


class EnableCLI(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.project = self.root / "project"
        self.backups = self.root / "backups"
        self.project.mkdir()
        self.backups.mkdir()
        self.agents = self.project / "AGENTS.md"
        self.backup = ("--backup-dir", self.backups)
        body = Path("curious/data/wonder.md").read_text(encoding="utf8").strip()
        self.block = f"{START}\n{body}\n{END}"

    def snapshot(self):
        return {p: (p.read_bytes(), p.stat().st_mtime_ns) if p.is_file() else None
                for p in self.root.rglob("*")}

    def unchanged(self, *args, expected=2):
        before = self.snapshot()
        code, out, err = call("enable", *args)
        self.assertEqual(code, expected, err or out)
        self.assertEqual(self.snapshot(), before)
        return out

    def test_default_and_claude_create_only_one_self_contained_file(self):
        for host, filename in [((), "AGENTS.md"), (("--host", "claude"), "CLAUDE.md")]:
            with self.subTest(filename=filename):
                project = self.root / filename.lower()
                project.mkdir()
                code, _, err = call("enable", project, *host)
                self.assertEqual(code, 0, err)
                target = project / filename
                self.assertEqual(list(project.iterdir()), [target])
                self.assertEqual(target.read_text(encoding="utf8").strip(), self.block)
                self.unchanged(project, *host, expected=0)
        self.assertEqual(list(self.backups.iterdir()), [])

    def test_preview_does_not_create_append_or_back_up(self):
        for args in [(), self.backup]:
            preview = self.unchanged(self.project, "--preview", *args, expected=0)
            self.assertIn(self.block, preview.replace("\r\n", "\n"))
            if not self.agents.exists():
                self.agents.write_bytes("保留项目约定\nKeep local rules.".encode())
        self.unchanged(self.project, "--preview", expected=0)

    def test_verified_external_backup_and_byte_preserving_append_once(self):
        original = "\ufeff# Project rules\r\n先读说明。\r\nKeep this line.".encode()
        self.agents.write_bytes(original)
        inside = self.project / "copies"
        inside.mkdir()
        for args in [(), ("--backup-dir", inside), ("--backup-dir", self.root / "absent")]:
            with self.subTest(args=args):
                self.unchanged(self.project, *args)
        code, _, err = call("enable", self.project, "--host", "codex", *self.backup)
        self.assertEqual(code, 0, err)
        saved, = self.backups.iterdir()
        self.assertRegex(saved.name, r"^AGENTS\.md\.\d")
        self.assertEqual(saved.read_bytes(), original)
        result = self.agents.read_bytes()
        self.assertTrue(result.startswith(original))
        appended = result[len(original):].decode().replace("\r\n", "\n")
        self.assertEqual(appended.strip(), self.block)
        self.unchanged(self.project, *self.backup, expected=0)
        self.unchanged(self.project, expected=0)

    def test_edited_duplicate_or_incomplete_blocks_are_left_alone(self):
        altered = self.block.replace(END, "保留我的修改\n" + END)
        for i, contents in enumerate([altered, self.block + "\n" + self.block, START, END]):
            with self.subTest(case=i):
                project = self.root / str(i)
                project.mkdir()
                (project / "AGENTS.md").write_bytes(contents.encode())
                self.unchanged(project, *self.backup)

    def test_existing_instructions_are_not_shadowed(self):
        self.agents.write_bytes(b"Keep these instructions.")
        self.unchanged(self.project, "--host", "claude", *self.backup)
        (self.project / "AGENTS.override.md").write_bytes(b"Override.")
        self.unchanged(self.project, *self.backup)

    def test_missing_project_directory_target_and_size_limit(self):
        self.unchanged(self.root / "missing", *self.backup)
        self.agents.mkdir()
        self.unchanged(self.project, *self.backup)
        (self.project / "CLAUDE.md").write_bytes(b"x" * (32 * 1024))
        self.unchanged(self.project, "--host", "claude", *self.backup)

    def test_hard_link_is_never_edited(self):
        original = self.root / "outside.md"
        original.write_bytes(b"Shared instructions")
        os.link(original, self.agents)
        self.unchanged(self.project, *self.backup)
