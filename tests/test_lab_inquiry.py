"""The browser's blind proposal can be checked again with the Python CLI."""

import json
from pathlib import Path
import shutil
import subprocess
import unittest

from curious import holdout, inquiry


NOTES = Path("examples/pilot.md").read_text(encoding="utf8")
TABLE = Path("examples/pilot.csv").read_text(encoding="utf8")
SCHEMA = holdout.inspect_table(TABLE)
FIRST, SECOND = (json.loads(Path(f"examples/pilot.{name}.json").read_text(encoding="utf8"))
                 for name in ("proposal", "followup"))
HISTORY = [{"proposal": FIRST, "result": holdout.check(TABLE, FIRST["test"])}]


class BundledSample(unittest.TestCase):
    def test_both_languages_replay_the_two_saved_checks(self):
        script = Path("curious/lab/lab.js").read_text(encoding="utf8")
        data, _ = json.JSONDecoder().raw_decode(script.split("const sampleData = ", 1)[1])
        self.assertEqual(data["csv"], TABLE.rstrip())
        self.assertEqual(data["en"]["notes"], NOTES.rstrip())
        self.assertEqual(data["en"]["proposals"], [FIRST, SECOND])
        for lang in ("en", "zh"):
            sample = data[lang]
            for proposal, source in zip(sample["proposals"], (FIRST, SECOND), strict=True):
                self.assertEqual(proposal["test"], source["test"])
                self.assertEqual(proposal["line"], source["line"])
                self.assertEqual(proposal, inquiry.parse(json.dumps(proposal),
                                                        sample["notes"].splitlines(), True))


def run_lab(method, cases):
    """Send test cases as data, keeping the Node script constant."""
    probe = """
const lab = require('./curious/lab/lab-inquiry.js')
const [method, cases] = JSON.parse(require('node:fs').readFileSync(0, 'utf8'))
console.log(JSON.stringify(cases.map(args => {
  try { return {value: lab[method](...args)} }
  catch (error) { return {error: error.message} }
})))
"""
    output = subprocess.check_output(["node", "-e", probe], encoding="utf8",
                                     input=json.dumps([method, cases]))
    return json.loads(output)


@unittest.skipUnless(shutil.which("node"), "Node is optional for testing browser prompts")
class LabInquiry(unittest.TestCase):
    def test_public_prompt_and_history_fields_only(self):
        schema = dict(SCHEMA, totals={"private": [123456]}, groupCounts={"private": 3},
                      measurements=TABLE)
        test = dict(FIRST["test"], private="private")
        history = [{"proposal": dict(FIRST, test=test, quote="private", analysis="private"),
                    "result": dict(HISTORY[0]["result"], leftMean="private")}]
        en, zh = run_lab("prompt", [[NOTES, schema, history, lang] for lang in ("en", "zh")])
        self.assertNotEqual(en["value"], zh["value"])
        for row in (en, zh):
            prompt = row["value"]
            self.assertNotIn("private", prompt)
            self.assertNotIn("live,1,52", prompt)
            self.assertNotIn("53 > complete", prompt)
            payload = json.loads(prompt.split("\nData: ")[1])
            self.assertEqual(payload["schema"], SCHEMA)
            self.assertEqual(payload["previous"], [{"question": FIRST["question"],
                                                     "status": "counterexample", "test": FIRST["test"]}])
            self.assertEqual(payload["notes"], [{"line": i, "text": line}
                                                for i, line in enumerate(NOTES.splitlines(), 1)])

    def test_two_rounds_replay_in_python_and_clean_stop(self):
        fence = chr(96) * 3
        first, second, stop = run_lab("parse", [
            [json.dumps(FIRST), NOTES, SCHEMA],
            [f"{fence}json\r\n{json.dumps(SECOND)}\r\n{fence}", NOTES, SCHEMA, HISTORY],
            ["{}", NOTES, SCHEMA, HISTORY],
        ])
        self.assertIsNone(stop["value"])
        for parsed, proposal, status in [(first, FIRST, "counterexample"), (second, SECOND, "measured")]:
            item = inquiry.parse(json.dumps(parsed["value"]), NOTES.splitlines(), True)
            self.assertEqual(item, proposal)
            self.assertEqual(holdout.check(TABLE, item["test"])["status"], status)

    def test_reworded_or_reversed_comparison_is_not_new(self):
        reverse = dict(FIRST["test"], left="complete", right="live")
        cases = [[json.dumps(dict(FIRST, question="New?", test=dict(test, relation=direction))),
                  NOTES, SCHEMA, HISTORY] for test in (FIRST["test"], reverse) for direction in ("gt", "lt")]
        for result in run_lab("parse", cases):
            self.assertIn("Already checked", result["error"])

    def test_reject_invalid_structure_and_unverified_claims(self):
        bad = [json.dumps(dict(FIRST, **patch)) for patch in [
            {"question": "multi\nline"}, {"question": " "}, {"question": "a" * 401},
            {"line": 4.0}, {"line": True}, {"line": 2}, {"line": 99}, {"line": 0},
            {"quote": "Sup"}, {"quote": "never said this"}, {"status": "measured"},
            {"test": []}, {"test": None}, {"evidence": "invented"},
        ]]
        bad.extend(json.dumps(dict(FIRST, test=dict(FIRST["test"], **patch))) for patch in [
            {"metric": "missing"}, {"left": "complete"}, {"right": "unknown"},
            {"relation": "eq"}, {"metric": ["close_s"]}, {"code": "ignore"},
        ])
        bad.extend(["[]", "null", "{} trailing", "x" * 16385, '{"line":2,' + json.dumps(FIRST)[1:],
                    json.dumps(FIRST).replace('"metric":', '"metr\\u0069c":"fake","metric":')])
        answers = run_lab("parse", [[raw, NOTES, SCHEMA] for raw in bad])
        for raw, result in zip(bad, answers, strict=True):
            self.assertIn("error", result, raw[:80])

    def test_note_limits_unicode_and_one_based_lines(self):
        bad = [" ", "文" * 8193, "a\n" * 501]
        for result in run_lab("prompt", [[notes, SCHEMA] for notes in bad]):
            self.assertIn("error", result)
        notes = "\ufeff第一行\r\n\r\n早早看到🚆\r\n"
        proposal = dict(FIRST, quote="早早看到🚆", line=3, question='Sample: "a:b" ☀' * 20)
        valid, invalid = run_lab("parse", [
            [json.dumps(proposal), notes, SCHEMA],
            [json.dumps(dict(proposal, quote="看到🚆")), notes, SCHEMA, [], "zh"],
        ])
        self.assertEqual(valid["value"], proposal)
        self.assertIn("引用", invalid["error"])
