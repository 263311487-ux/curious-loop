"""Filesystem boundaries for top-level exploration."""

import itertools
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from curious import scope


class ScopeTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "project"
        self.root.mkdir()

    def add(self, name, data=b""):
        path = self.root / name
        with path.open("xb") as stream:
            stream.write(data)
        return path

    def test_only_selected_top_level_files_and_stable_order(self):
        self.add("Z.MD", b"\xef\xbb\xbfline\r\n")
        self.add("Package.JSON", b"{}")
        self.add("a.CsV")
        self.add(".private.md")
        self.add("other.json")
        folder = self.root / "notes.md"
        folder.mkdir()
        self.add("notes.md/nested.md")
        expected = [self.root / name for name in ("a.CsV", "Package.JSON", "Z.MD")]
        self.assertEqual(scope.scan(self.root), expected)
        self.assertEqual(scope.read(self.root / "Z.MD"), "line\r\n")
        for name in [".private.md", "other.json", "notes.md", "no-file.csv"]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                scope.read(self.root / name)

    def test_relative_directory_and_missing_root(self):
        original = Path.cwd()
        try:
            os.chdir(self.root.parent)
            self.add("README.md", b"plain")
            paths = scope.scan(Path("project"))
            self.assertEqual(paths, [Path("project/README.md")])
            self.assertEqual(scope.read(paths[0]), "plain")
            for root in [Path("missing"), paths[0]]:
                with self.assertRaises(ValueError):
                    scope.scan(root)
        finally:
            os.chdir(original)

    def test_links_are_excluded_and_linked_ancestors_rejected(self):
        original = self.add("target.md")
        alias = self.root.parent / "alias"
        try:
            alias.symlink_to(self.root, target_is_directory=True)
            (self.root / "link.md").symlink_to(original)
        except OSError as exc:
            self.skipTest(f"Symlinks unavailable: {exc}")
        (self.root / "sub").mkdir()
        self.assertEqual(scope.scan(self.root), [original])
        for root in (alias, alias / "sub", alias / ".." / "project"):
            with self.subTest(root=root), self.assertRaises(ValueError):
                scope.scan(root)
        for path in (self.root / "link.md", alias / "target.md"):
            with self.assertRaises(ValueError):
                scope.read(path)

    def test_hardlinks_and_changed_identity(self):
        path = self.add("original.md", b"1")
        other = self.add("other.csv", b"2")
        opened = other.stat()
        with patch.object(scope.os, "fstat", return_value=opened), self.assertRaisesRegex(ValueError, "changed"):
            scope.read(path)
        os.link(path, self.root / "also.md")
        self.assertEqual(scope.scan(self.root), [other])
        with self.assertRaises(ValueError):
            scope.read(path)

    def test_windows_attributes_and_nonportable_names(self):
        for attr in (stat.FILE_ATTRIBUTE_HIDDEN, stat.FILE_ATTRIBUTE_REPARSE_POINT):
            info = SimpleNamespace(st_mode=stat.S_IFREG, st_nlink=1, st_file_attributes=attr)
            self.assertFalse(scope._plain(info))
        for name in ["a:b.md", "a\\b.csv", "a\nb.md", ".file.md"]:
            self.assertFalse(scope._supported(name))

    def test_case_conflict(self):
        self.add("Straße.md")
        try:
            self.add("STRASSE.md")
        except FileExistsError:
            self.skipTest("Filesystem already rejects these equivalent names")
        with self.assertRaisesRegex(ValueError, "distinct"):
            scope.scan(self.root)

    def test_unsupported_entries_count_toward_directory_limit(self):
        entry = SimpleNamespace(name="unused.txt")
        with patch.object(scope.os, "scandir") as scan:
            scan.return_value.__enter__.return_value = itertools.repeat(entry, 4096)
            self.assertEqual(scope.scan(self.root), [])
            scan.return_value.__enter__.return_value = itertools.repeat(entry, 4097)
            with self.assertRaisesRegex(ValueError, "4096"):
                scope.scan(self.root)

    def test_file_count_limits(self):
        for i in range(12):
            self.add(f"note{i}.md")
        for i in range(8):
            self.add(f"table{i}.csv")
        self.add("package.json")
        self.assertEqual(len(scope.scan(self.root)), 21)
        self.add("extra.CSV")
        with self.assertRaisesRegex(ValueError, "8 CSV"):
            scope.scan(self.root)

    def test_markdown_count_limit(self):
        for i in range(13):
            self.add(f"note{i}.md")
        with self.assertRaisesRegex(ValueError, "12 Markdown"):
            scope.scan(self.root)

    def test_aggregate_bytes_and_utf8(self):
        limit = self.add("limit.md", b"x" * 1_048_576)
        self.assertEqual(len(scope.read(limit)), 1_048_576)
        self.assertEqual(scope.scan(self.root), [limit])
        invalid = self.add("invalid.md", b"\xff")
        with self.assertRaisesRegex(ValueError, "UTF-8"):
            scope.read(invalid)
        with self.assertRaisesRegex(ValueError, "totaling"):
            scope.scan(self.root)

    def test_oversized_individual_files(self):
        large = self.add("package.json", b"x" * 1_048_577)
        with self.assertRaisesRegex(ValueError, "1 MiB"):
            scope.scan(self.root)
        with self.assertRaisesRegex(ValueError, "1 MiB"):
            scope.read(large)
