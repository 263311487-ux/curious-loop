"""Check the offline page against the pinned, abbreviated example."""

from base64 import b64encode
import hashlib
import json
from pathlib import Path
import re
import unittest

from curious.docs_probe import discover
from tools import build_scripts


class ScriptsPage(unittest.TestCase):
    def test_inline_scripts_match_hashes_and_read_only_policy(self):
        html = build_scripts.build()
        self.assertNotIn("<script src=", html)
        self.assertIn("default-src 'none'", html)
        self.assertIn("form-action 'none'", html)
        scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
        self.assertEqual(scripts, [Path(path).read_text(encoding="utf8") for path in build_scripts.SCRIPTS])
        hashes = [b64encode(hashlib.sha256(s.encode()).digest()).decode() for s in scripts]
        policy = re.search(r"script-src ([^;]+);", html)[1]
        self.assertEqual(policy.split(), [f"'sha256-{digest}'" for digest in hashes])

    def test_control_clears_the_one_documented_difference(self):
        source = Path("scripts.js").read_text(encoding="utf8")
        snapshots, _ = json.JSONDecoder().raw_decode(source.split("const snapshots = ", 1)[1])
        before, change, data = snapshots
        self.assertEqual(before["version"], change["version"])
        self.assertEqual(before["commands"], change["commands"])
        self.assertEqual(before["firstLine"], change["firstLine"])
        self.assertEqual(before["firstLine"], 940)
        self.assertIn("check", before["names"])
        self.assertNotIn("check", change["names"])
        self.assertEqual(change["names"], data["names"])
        for snapshot in snapshots:
            self.assertIn(snapshot["revision"], Path("docs/field-notes.md").read_text(encoding="utf8"))
        self.assertEqual(data["revision"], "1f0692ee48a68404e9c7f2764d95b863a891f17b")
        self.assertIn(data["revision"], Path("docs/field-notes.md").read_text(encoding="utf8"))
        self.assertEqual(data["commands"], ["npm run bench", "npm run browserify", "npm run check"])
        self.assertEqual(data["names"], ["browserify", "bench", "lint", "test"])
        text = "\n" * (data["firstLine"] - 2) + "~~~sh\n" + "\n".join(data["commands"]) + "\n~~~"
        manifest = json.dumps({"scripts": dict.fromkeys(data["names"], "")})
        row, = discover(text, "README.md", manifest)
        self.assertEqual(row["source"], "README.md:960")
        self.assertIn("check", row["evidence"])
        self.assertEqual(discover(text.replace("npm run check", "npm run lint"), "README.md", manifest), [])
