"""The first-run notebook works offline and replays the advertised six samples."""

from base64 import b64encode
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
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

    @unittest.skipUnless(shutil.which("node"), "Node is optional for browser checks")
    def test_simulations_require_all_six_fields_of_the_original_reply(self):
        probe = """
const {matches} = require('./sample-checks.js')
const assert = require('node:assert/strict')
const samples = JSON.parse(require('node:fs').readFileSync(0, 'utf8'))
for (const {proposals} of Object.values(samples)) {
  for (const saved of proposals) {
    assert.ok(matches(saved, Object.fromEntries(Object.entries(saved).reverse())))
    for (const key of Object.keys(saved)) {
      assert.ok(!matches(saved, {...saved, [key]: key === 'line' ? 4 : 'Edited'}))
    }
    for (const other of [null, {}, {...saved, extra: true}, ...proposals.filter(p => p !== saved)]) {
      assert.ok(!matches(saved, other))
    }
  }
}
"""
        subprocess.run(["node", "-e", probe], input=json.dumps(samples()), check=True, encoding="utf8")

    @unittest.skipUnless(shutil.which("node"), "Node is optional for browser checks")
    def test_simulated_totals_and_differences_match_the_questions(self):
        probe = """
const {compare} = require('./sample-checks.js')
const cases = JSON.parse(require('node:fs').readFileSync(0, 'utf8'))
console.log(JSON.stringify(cases.map(args => compare(...args))))
"""
        cases = [(sample, lang, scenario) for sample in ("preview", "support", "reminders")
                 for lang in ("en", "zh") for scenario in ("A", "B")]
        output = subprocess.check_output(["node", "-e", probe], input=json.dumps(cases), encoding="utf8")
        for (case, lang, scenario), result in zip(cases, json.loads(output), strict=True):
            with self.subTest(case=case, lang=lang, scenario=scenario):
                rows = [pair for label, *pair in result["rows"]]
                self.assertEqual(result["delta"], rows[-1][1] - rows[-1][0])
                first = scenario == "A"
                if case == "reminders":
                    self.assertEqual(rows[0], [12, 8])
                    self.assertEqual(rows[-1], [80, 80 if first else 88])
                    self.assertEqual([sum(col) for col in zip(*rows, strict=True)], [100, 100])
                elif case == "support":
                    self.assertEqual(rows, [[20, 14], [60, 45], [8, 15 if first else 5]])
                elif lang == "zh":
                    self.assertEqual(rows, [[4, 1], [9, 9], [20, 35 if first else 14]])
                else:
                    self.assertEqual(rows, [[0, 3], [9, 9 if first else 12], [9, 6 if first else 9]])
                self.assertTrue(result["next"])

    @unittest.skipUnless(shutil.which("node"), "Node is optional for browser checks")
    def test_extra_prose_is_rejected_with_instructions_to_fix_it(self):
        for lang, sample in samples().items():
            raw = "Answer " + json.dumps(sample["proposals"][0]) + " End"
            result, = run_lab("noteReply", [[raw, sample["notes"], lang]])
            self.assertIn("{" if lang == "en" else "开场白", result["error"])
