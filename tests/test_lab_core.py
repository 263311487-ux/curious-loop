"""Compare the no-install lab with the Python CSV reader and exact mean checks."""

import json
from pathlib import Path
import shutil
import subprocess
from unittest import TestCase, skipUnless

from curious import holdout


CSV = "group,x\nA,1\nA,2\nB,3\nB,4\n"
TEST = {"metric": "x", "left": "A", "right": "B", "relation": "lt"}


def browser(cases):
    # JSON round trip checks that serializing the schema cannot reveal the sums.
    probe = """
const core = require('./curious/lab/lab-core.js')
const cases = JSON.parse(require('fs').readFileSync(0, 'utf8'))
console.log(JSON.stringify(cases.map(([csv, test]) => {
  try {
    const schema = core.parse(csv)
    return {schema, result: core.check(schema, test)}
  } catch (err) {
    return {error: err.message, zh: err.zh, code: err.code, line: err.line}
  }
})))
"""
    return json.loads(subprocess.check_output(["node", "-e", probe], input=json.dumps(cases),
                                              encoding="utf8", timeout=20))


@skipUnless(shutil.which("node"), "Node is optional for verifying the browser lab")
class LabCore(TestCase):
    def compare(self, cases):
        for (text, test), actual in zip(cases, browser(cases), strict=True):
            with self.subTest(csv=text[:60], test=test):
                self.assertEqual(actual.get("schema"), holdout.inspect_table(text), actual)
                expected = holdout.check(text, test)
                result = actual["result"]
                self.assertEqual(result["status"], expected["status"])
                self.assertEqual(result["leftCount"], expected["counts"]["left"])
                self.assertEqual(result["rightCount"], expected["counts"]["right"])
                comparison = (f"{test['left']} {result['leftMean']} {result['observed']} "
                              f"{test['right']} {result['rightMean']}")
                self.assertIn(comparison, expected["steps"][-1]["detail"])

    def rejected(self, cases):
        for (text, test), actual in zip(cases, browser(cases), strict=True):
            with self.subTest(csv=str(text)[:60], test=test):
                with self.assertRaises(ValueError):
                    holdout.check(text, test)
                self.assertTrue(actual.get("code") and actual.get("zh") and actual.get("error"), actual)
                self.assertNotIn("PRIVATE-VALUE", str(actual))

    def test_pilot_and_quoted_csv(self):
        pilot = Path("examples/pilot.csv").read_text(encoding="utf8")
        cases = [(pilot, json.loads(Path("examples", f"pilot.{name}.json").read_text(encoding="utf8"))["test"])
                 for name in ("proposal", "followup")]
        self.compare(cases + [
            ('\ufeff\r\n" score ",group,other\r\n1,"A,""B",9\r\n2,"A,""B",9\r\n\r\n3,甲,0\r4,甲,1',
             {**TEST, "metric": "score", "left": 'A,"B', "right": "甲"}),
            ("group,x\n🚲,1\n🚲,2\n高,0\n高,-1\n豈,1\n豈,2", {**TEST, "left": "🚲", "right": "高"}),
            ("group,__proto__\nconstructor,1\nconstructor,2\nA,9\nA,0",
             {**TEST, "metric": "__proto__", "right": "constructor"}),
            (CSV + "A,1\n" * 9996, TEST),
        ])

    def test_exact_numbers(self):
        tables = [
            "A,.1\nA,+0.2\nB,0.15\nB,15e-2",
            "A,-0\nA,-1\nA,0\nB,-.75\nB,-25E-2",
            "A,1\nA,1.000000000000000001\nB,1\nB,1",
            "A,1.e-18\nA,+" + "9" * 30 + "e18\nB,1e-18\nB,1e+018",
            "A,1\n" * 6 + "A,0\nB,0\nB,0",
        ]
        self.compare([("group,x\n" + table, {**TEST, "relation": direction})
                      for table in tables for direction in ("lt", "gt")])

    def test_invalid_test(self):
        tests = [None, [], {}, {**TEST, "extra": 1}, {**TEST, "right": "A"},
                 {**TEST, "left": "C"}, {**TEST, "metric": "group"}, {**TEST, "relation": "ge"},
                 *({**TEST, key: None} for key in TEST)]
        self.rejected([(CSV, test) for test in tests])

    def test_invalid_csv(self):
        tables = [
            None, "", "group\nA\nB", "group,group\n", "group,x, x \n", "group,x,\n",
            "group," + ",".join(f"x{i}" for i in range(17)) + "\n", "group,x\nA,1\nA,2\n",
            CSV + 'C,1\n', CSV + 'A,0,1', CSV + '"A,1', CSV + '"A"x,1', CSV + '"A\nB",1',
            CSV + 'A,\n', CSV + ' ,1', CSV + 'A\t,9', CSV + "X" * 81 + ",1",
            CSV + "A,1\n" * 9997, CSV + "".join(f"{i},1\n{i},2\n" for i in range(63)),
            CSV + "字" * 350000,
            "group,x,y\nA,1,9\nA,2,9\nB,3,9\nB,4,PRIVATE-VALUE",
        ]
        tables.extend(CSV + f"A,{n}" for n in ("NaN", "inf", "1/2", "１２", "1e19", "1e-19",
                                               "1" * 31, ".8e-18", "1e1000", " 1 \t"))
        self.rejected([(text, TEST) for text in tables])
