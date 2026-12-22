"""Check the offline page against the pinned, abbreviated example."""

from base64 import b64encode
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import unittest

from curious.docs_probe import discover
from tools import build_scripts


class PageInputs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fields = {}
        self.targets = []
        self.ids = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if "aria-controls" in attrs:
            self.targets.append(attrs["aria-controls"])
        if tag == "textarea":
            self.fields[attrs["id"]] = attrs


class ScriptsPage(unittest.TestCase):
    def test_pasted_example_is_editable_and_targets_exist(self):
        form = PageInputs()
        form.feed(build_scripts.build())
        self.assertEqual(len(set(form.ids)), len(form.ids))
        self.assertTrue(set(form.targets) <= set(form.ids))
        for name in ("readmeText", "packageText"):
            self.assertEqual(form.fields[name]["autocomplete"], "off")
            self.assertEqual(form.fields[name]["spellcheck"], "false")
        guide = form.fields["readmeText"]["placeholder"]
        package = form.fields["packageText"]["placeholder"]
        row, = discover(guide, "excerpt", package)
        self.assertEqual(row["source"], "excerpt:1")
        self.assertEqual(discover(guide.replace("check", "lint"), "excerpt", package), [])

    def test_replay_preserves_the_saved_question_and_two_commands(self):
        page = build_scripts.build()
        notes = Path("docs/field-notes.md").read_text(encoding="utf8").replace("`", "")
        for detail in ("Which package and version is the npm run check example on line 960 intended for?",
                       "指南第 960 行的 npm run check 针对哪个包、哪个版本？",
                       "jshint .", "eslint ./lib/ --ext .js"):
            self.assertIn(detail, page)
            self.assertIn(detail, notes)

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
