"""Check that all delivery paths carry the same inspectable routine."""

from base64 import b64encode
from hashlib import sha256
from html import unescape
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from curious import enable
from test_cli import call
from tools import build_wonder


class WonderTests(TestCase):
    def test_preview_web_and_installed_text_are_identical(self):
        html = build_wonder.build()
        block = unescape(re.search(r'<pre id="routine">(.*?)</pre>', html, re.S)[1])
        with TemporaryDirectory() as tmp:
            path = Path(tmp).resolve()
            code, preview, err = call("enable", path, "--preview")
            self.assertEqual((code, err), (0, ""))
            self.assertIn(block, preview)
            self.assertEqual(call("enable", path)[0], 0)
            self.assertEqual((path / "AGENTS.md").read_text(encoding="utf8"), block)
        self.assertNotIn("{{ROUTINE}}", html)
        self.assertNotIn("<script src=", html)
        source, = re.findall(r"<script>(.*?)</script>", html, re.S)
        digest = b64encode(sha256(source.encode("utf8")).digest()).decode()
        self.assertIn(f"script-src 'sha256-{digest}'", html)

    def test_failed_backup_cannot_append(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            project = root / "work"
            project.mkdir()
            target = project / "AGENTS.md"
            target.write_bytes(b"Keep this")
            with patch.object(Path, "read_bytes", return_value=b"damaged"):
                code, _, err = call("enable", project, "--backup-dir", root)
            self.assertEqual(code, 2)
            self.assertIn("verification failed", err)
            self.assertEqual(target.read_bytes(), b"Keep this")

    def test_external_edit_during_backup_cannot_be_covered_up(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            project = root / "work"
            project.mkdir()
            target = project / "AGENTS.md"
            target.write_bytes(b"Keep this")
            backup = enable._backup

            def edit(*args):
                result = backup(*args)
                with target.open("ab") as stream:
                    stream.write(b" too")
                return result

            with patch.object(enable, "_backup", side_effect=edit):
                self.assertEqual(call("enable", project, "--backup-dir", root)[0], 2)
            self.assertEqual(target.read_bytes(), b"Keep this too")
            self.assertEqual(next(root.glob("*.bak")).read_bytes(), b"Keep this")
