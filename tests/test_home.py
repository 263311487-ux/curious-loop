"""The first-run notebook works offline and replays the advertised six samples."""

from base64 import b64encode
import hashlib
import json
from pathlib import Path
import re
import shutil
import unittest

from curious import inquiry
from tools import build_home
from test_lab_inquiry import run_lab
from test_note_leads import find


def samples():
    source = Path("home.js").read_text(encoding="utf8")
    data, _ = json.JSONDecoder().raw_decode(source.split("const examples = ", 1)[1])
    return data


class NotebookHome(unittest.TestCase):
    def test_script_hashes_match_the_offline_page(self):
        html = build_home.build()
        self.assertNotIn("<script src=", html)
        self.assertIn("default-src 'none'", html)
        scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
        self.assertEqual(scripts, [Path(path).read_text(encoding="utf8") for path in build_home.SCRIPTS])
        policy = re.search(r"script-src ([^;]+);", html)[1]
        digests = [b64encode(hashlib.sha256(s.encode()).digest()).decode() for s in scripts]
        self.assertEqual(policy.split(), [f"'sha256-{digest}'" for digest in digests])

    def test_saved_replies_are_valid_open_proposals(self):
        data = samples()
        self.assertEqual(set(data), {"en", "zh"})
        for sample in data.values():
            lines = sample["notes"].splitlines()
            self.assertEqual(len(lines), 3)
            self.assertEqual([p["line"] for p in sample["proposals"]], [1, 2, 3])
            for reply in sample["proposals"]:
                self.assertEqual(inquiry.parse(json.dumps(reply), lines, False), reply)

    @unittest.skipUnless(shutil.which("node"), "Node is optional for browser checks")
    def test_each_permalink_round_trips_only_its_own_excerpt(self):
        prompts, replies, expected = [], [], []
        for lang, sample in samples().items():
            notes = sample["notes"]
            leads, = find(notes)
            self.assertEqual([r["line"] for r in leads], [1, 2, 3])
            for lead, reply in zip(leads, sample["proposals"], strict=True):
                args = [notes, lang, lead]
                prompts.append(args)
                replies.append([json.dumps(reply), *args])
                expected.append(reply)
        self.assertEqual(run_lab("noteReply", replies), [{"value": item} for item in expected])
        results = run_lab("notePrompt", prompts)
        for (_, _, lead), result in zip(prompts, results, strict=True):
            data = json.loads(result["value"].split("\nData: ")[1])
            self.assertEqual(data["notes"], [{"line": lead["line"], "text": lead["quote"]}])
