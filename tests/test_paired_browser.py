"""Check that the offline paired comparison agrees with Python on the same CSV."""

import json
import shutil
import subprocess
from unittest import TestCase, skipUnless

from curious import paired


HEADER = "task,group,before,after\n"


def browser(cases):
    script = """
const api = require('./curious/paired/paired-core.js')
if (globalThis.CuriousPaired !== api) throw new Error('Module and browser APIs differ')
const cases = JSON.parse(require('node:fs').readFileSync(0, 'utf8'))
console.log(JSON.stringify(cases.map(text => {
  try {
    return api.analyze(text)
  } catch (error) {
    return {error: error.message, zh: error.zh}
  }
})))
"""
    output = subprocess.check_output(["node", "-e", script], input=json.dumps(cases),
                                     encoding="utf8", timeout=20)
    return json.loads(output)


@skipUnless(shutil.which("node"), "Node is optional for browser parity checks")
class PairedBrowser(TestCase):
    def compare(self, cases):
        replies = browser(cases)
        for index, (text, report) in enumerate(zip(cases, replies, strict=True)):
            with self.subTest(index=index):
                self.assertEqual(report, paired.analyze(text))
        return replies

    def rejected(self, cases):
        for index, (text, result) in enumerate(zip(cases, browser(cases), strict=True)):
            with self.subTest(index=index):
                with self.assertRaises(ValueError):
                    paired.analyze(text)
                self.assertTrue(result.get("error") and result.get("zh"), result)
                self.assertNotIn("PRIVATE-VALUE", str(result))

    def test_equal_totals_hide_opposite_changes(self):
        report, unchanged = self.compare([
            HEADER + "z,g,1,0\na,g,0,1\nb,g,1,1\nc,g,0,0\n",
            HEADER + "z,g,1,1\na,g,0,0\nb,g,1,1\nc,g,0,0\n",
        ])
        self.assertEqual((report["before"], report["after"], report["net"]), (2, 2, 0))
        self.assertEqual([row["task"] for row in report["changes"]], ["z", "a"])
        self.assertEqual(unchanged["changes"], [])

    def test_csv_quotes_spaces_and_unicode(self):
        report, = self.compare([
            '\ufeff\r\n"task",group,before,after\r\n" t,a ","🚲","0",1\r\n\r\n'
            '"a""b", 豈 ,1,0\rt"b,中文,0,1\n__proto__,constructor,0,0\n'
            'constructor,__proto__,1,1\n' + "🚲" * 120 + ",中文,1,0",
        ])
        self.assertEqual([group["group"] for group in report["groups"]],
                         ["__proto__", "constructor", "中文", "豈", "🚲"])
        self.assertEqual(report["changes"][0], {"task": "t,a", "group": "🚲", "before": 0, "after": 1})

    def test_reject_ambiguous_rows_and_headers(self):
        self.rejected([
            None, "", HEADER, "\ufeff\ufeff" + HEADER + "t,g,0,1",
            "task,group,after,before\nt,g,1,0", " task,group,before,after\nt,g,1,0",
            "task,group,before,before\nt,g,0,1",
            *(HEADER + row for row in [
                ",g,1,1", "t, ,0,1", "t,,1,1", "t,g,1", "t,g,0,1,", "t\t,g,1,0",
                "t,\u00a0,1,0", "t,\x00,1,0", "t,g,0,1\n t ,other,1,1",
                't,"PRIVATE-VALUE"x,0,1', 't,"PRIVATE-VALUE,1,0', 't,"two\nlines",0,1',
                "🚲" * 121 + ",g,0,1", "t," + "字" * 121 + ",0,1",
            ]),
            *(HEADER + "PRIVATE-VALUE,g," + pair for pair in
              ("0, 1", "1 ,0", "1,1.0", "1,01", "false,true", "0,２", "2,1", "-1,0", "1,")),
        ])

    def test_row_group_and_utf8_boundaries(self):
        rows = HEADER + "".join(f"{i},{i % 100},1,1\n" for i in range(10_000))
        # Keep the extra bytes in empty lines to isolate the byte limit.
        small = "\ufeff" + HEADER + "任务,甲,0,1\n"
        exact = small + "\n" * (1_048_576 - len(small.encode()))
        self.compare([rows, exact])
        self.rejected([rows + "last,1,0,1", rows.replace("0,0,1,1", "0,new,1,1", 1), exact + "\n"])

    def test_paste_checks_utf8_size_before_inserting_text(self):
        script = """
const {checkSize} = require('./curious/paired/paired-core.js')
const assert = require('node:assert/strict')
const prefix = 'a'.repeat(1048573)
assert.doesNotThrow(() => checkSize(prefix + '字'))
assert.throws(() => checkSize(prefix + '字x'), /1 MiB/)
assert.throws(() => checkSize('a'.repeat(1048577)), /1 MiB/)
"""
        subprocess.run(["node", "-e", script], check=True, timeout=10)
