"""Exercise the one-file lab and its browser content policy."""

from base64 import b64encode
from hashlib import sha256
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from curious import lab_export
from test_cli import call


NAMES = ("lab-core.js", "lab-inquiry.js", "lab.js")


class TestLabExport(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.target = self.root / "offline.html"

    def test_cli_uses_only_bundled_scripts_and_never_replaces_files(self):
        code, out, err = call("lab", "--html", self.target)
        self.assertEqual(code, 0, err)
        self.assertIn("Offline lab saved", out)
        data = self.target.read_bytes()
        self.assertNotIn(b"\r", data)
        html = data.decode("utf8")
        self.assertIn("Content-Security-Policy", html)
        self.assertIn("default-src 'none'", html)
        self.assertNotIn("script-src 'self'", html)
        self.assertNotRegex(html, r"<script\b[^>]*\bsrc=")
        sources = re.findall(r"<script>(.*?)</script>", html, re.S)
        self.assertEqual(sources, [Path("curious", "lab", name).read_text(encoding="utf-8-sig")
                                   for name in NAMES])
        policy = re.search(r"script-src ([^;]+);", html)[1]
        hashes = [b64encode(sha256(body.encode()).digest()).decode() for body in sources]
        self.assertEqual(policy.split(), [f"'sha256-{digest}'" for digest in hashes])
        self.assertEqual(call("lab", "--html", self.target)[0], 2)
        self.assertEqual(self.target.read_bytes(), data)
        self.assertEqual(list(self.root.iterdir()), [self.target])

    def test_requires_html_filename(self):
        code, _, err = call("lab", "--html", self.root / "report.txt")
        self.assertEqual(code, 2)
        self.assertIn(".html", err)
        self.assertFalse(list(self.root.iterdir()))

    def fixture(self, name, source, extra=""):
        package = self.root / name
        folder = package / "lab"
        folder.mkdir(parents=True)
        tags = "\r\n".join(f'<script src="{script}"></script>' for script in NAMES)
        template = f"script-src 'self';\r\n{tags}\r\n{extra}"
        (folder / "lab.html").write_bytes(template.encode())
        for script in NAMES:
            (folder / script).write_bytes(source)
        return package

    def test_normalizes_bom_and_windows_line_endings_before_hashing(self):
        source = b"let word = 'hello'\nvoid word\n"
        package = self.fixture("crlf", b"\xef\xbb\xbf" + source.replace(b"\n", b"\r\n"))
        with patch.object(lab_export, "files", return_value=package):
            page = lab_export.render()
        expected = b64encode(sha256(source).digest()).decode()
        self.assertEqual(page.count(f"'sha256-{expected}'"), 3)
        self.assertEqual(page.count(f"<script>{source.decode()}</script>"), 3)

    def test_rejects_unexpected_tags_and_unsafe_fragments_before_writing(self):
        cases = [(b"ok", "<SCRIPT src='another.js'></SCRIPT>"),
                 (b"ok", "script-src 'self'"), (b"</ScRiPt >", ""),
                 (b"<!--", ""), (b"\x00", ""), (b"", "")]
        for i, (source, extra) in enumerate(cases):
            package = self.fixture(str(i), source, extra)
            with self.subTest(i=i), patch.object(lab_export, "files", return_value=package):
                with self.assertRaises(ValueError):
                    lab_export.export(self.target)
                self.assertFalse(self.target.exists())
