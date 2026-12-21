"""Replay the same paired predictions with the browser core and Python."""

import json
from pathlib import Path
import shutil
import subprocess
from unittest import TestCase, skipUnless

from curious import bridge


SAMPLES = json.loads(Path("curious/data/bridge.json").read_text(encoding="utf8"))
A, B, RAW = (SAMPLES["en"][key] for key in ("a", "b", "proposal"))


def prepare(a, b):
    return bridge.prepare([a["notes"], b["notes"]], [a["csv"], b["csv"]],
                          ["a.md", "b.md", "a.csv", "b.csv"])


def browser(method, cases):
    script = """
const api = require('./curious/bridge/bridge-core.js')
const [method, cases] = JSON.parse(require('node:fs').readFileSync(0, 'utf8'))
if (method === 'sample') {
  for (const [lang] of cases) api.sample(lang).a.notes = 'edited'
}
console.log(JSON.stringify(cases.map(args => {
  try { return {value: api[method](...args)} }
  catch (error) { return {error: error.message} }
})))
"""
    output = subprocess.check_output(["node", "-e", script], input=json.dumps([method, cases]),
                                     encoding="utf8", timeout=20)
    return json.loads(output)


@skipUnless(shutil.which("node"), "Node is optional for browser parity checks")
class BridgeBrowser(TestCase):
    def compare(self, cases):
        statuses = []
        for args, reply in zip(cases, browser("check", cases), strict=True):
            a, b, raw, lang = args
            with self.subTest(language=lang, proposal=raw[:80]):
                self.assertNotIn("error", reply)
                actual = reply["value"]
                proposal = bridge.parse(raw)
                expected = bridge.check(prepare(a, b), proposal, "Test")
                self.assertEqual(actual["status"], expected["status"])
                statuses.append(actual["status"])
                for key in "ab":
                    result = actual[key].pop("result")
                    check = expected["checks"][key]
                    self.assertEqual(result["status"], check["status"])
                    self.assertEqual({"left": result["leftCount"], "right": result["rightCount"]},
                                     check["counts"])
                    test = proposal[key]["test"]
                    comparison = (f"{test['left']} {result['leftMean']} {result['observed']} "
                                  f"{test['right']} {result['rightMean']}")
                    self.assertIn(comparison, check["evidence"])
                self.assertEqual(actual, dict(proposal, status=expected["status"]))
        return statuses

    def test_samples_are_independent_copies_and_replay_in_both_languages(self):
        cases = []
        copies = browser("sample", [["en"], ["zh"]])
        for lang, reply in zip(("en", "zh"), copies, strict=True):
            sample = SAMPLES[lang]
            self.assertEqual(reply["value"], sample)
            for csv in (sample["b"]["csv"], sample["alternative"]):
                cases.append([sample["a"], dict(sample["b"], csv=csv), sample["proposal"], lang])
        self.assertEqual(self.compare(cases), ["counterexample", "measured"] * 2)

    def test_exact_tie_and_sub_float_difference_on_side_a(self):
        tie = dict(A, csv="group,wait_min\nhalf_tray,.1\nhalf_tray,.2\nfull_tray,.15\nfull_tray,.15")
        close = dict(A, csv="group,wait_min\nhalf_tray,1\nhalf_tray,1.000000000000000001\n"
                            "full_tray,1\nfull_tray,1\nfull_tray,1")
        proposal = json.loads(RAW)
        proposal["a"]["test"]["relation"] = "gt"
        b = dict(B, csv=SAMPLES["en"]["alternative"])
        cases = [[a, b, raw, "en"] for a in (tie, close) for raw in (RAW, json.dumps(proposal))]
        self.assertEqual(self.compare(cases), ["counterexample"] * 3 + ["measured"])

    def test_prompt_only_shares_numbered_notes_and_schema(self):
        a = dict(A, notes="\ufeffFirst\r\n\r\n第三行\u2028End\n", private="HIDDEN")
        changed = dict(a, csv=a["csv"].replace("half_tray,3", "half_tray,987654.321"))
        self.assertNotEqual(a, changed)
        other = dict(B, csv=SAMPLES["en"]["alternative"])
        en, zh, new = [r["value"] for r in browser("prompt", [[a, B], [a, B, "zh"], [changed, other]])]
        self.assertEqual(en, new)
        self.assertNotEqual(en, zh)
        expected = json.loads(bridge.prompt(prepare(a, B)).split("\nData: ")[1])
        for prompt in (en, zh):
            self.assertEqual(json.loads(prompt.split("\nData: ")[1]), expected)
            self.assertNotIn("HIDDEN", prompt)
            self.assertNotIn("987654", prompt)

    def rejected_inputs(self, bad):
        prompts = browser("prompt", bad)
        checks = browser("check", [[a, b, "{}", "zh"] for a, b in bad])
        for index, (args, prompt, check) in enumerate(zip(bad, prompts, checks, strict=True)):
            with self.subTest(index=index):
                self.assertRaises(ValueError, prepare, *args)
                self.assertRegex(prompt["error"], "[a-z]")
                self.assertRegex(check["error"], "[\u4e00-\u9fff]")

    def accepted_inputs(self, pairs):
        for args, reply in zip(pairs, browser("prompt", pairs), strict=True):
            with self.subTest(pair=args):
                expected = json.loads(bridge.prompt(prepare(*args)).split("\nData: ")[1])
                self.assertEqual(json.loads(reply["value"].split("\nData: ")[1]), expected)

    def test_validate_both_inputs_before_prompt_or_abstention(self):
        bad = [(dict(A, notes=text), B) for text in (
            "  \r\n", "字" * 2731, "x\n" * 201, B["notes"].replace("\n", "\r\n").strip(),
        )]
        bad.extend([(A, dict(B, csv=csv)) for csv in (
            A["csv"].replace("\n", "\r\n"), "group,x\nA,1", B["csv"] + "\n" * 1048576,
        )])
        for source in (A, B):
            pasted = "Prefix\n" + source["csv"].replace("\n", "\r\n") + "Suffix"
            bad.extend([(dict(A, notes=pasted), B), (A, dict(B, notes=pasted))])
        self.rejected_inputs(bad)

    def test_reformatted_reordered_or_quoted_sample_is_still_one_sample(self):
        csv = 'group,x,y\nA,0,4\nA,2,6\nB,1,9\nB,1,9'
        copies = [
            csv.replace("group", '"group"').replace("A", '"A"'),
            csv.replace("0,4", "-0,40e-1").replace("2,6", "+02.0,.6e1"),
            "group,x,y\nB,1,9\nA,0,4\nB,1,9\nA,2,6",
            "y,group,x\n4,A,0\n6,A,2\n9,B,1\n9,B,1",
            '\ufeff"y","x","group"\r\n9,1,B\r\n6,2,A\r\n\r\n9,1,B\r\n4.00,-0," A "\r\n',
        ]
        self.rejected_inputs([(dict(A, csv=csv), dict(B, csv=other)) for other in copies])

    def test_different_rows_with_identical_means_are_separate_samples(self):
        csv = "group,x,y\nA,0,4\nA,2,6\nB,1,9\nB,1,9"
        others = [
            csv.replace("A,0,4\nA,2,6", "A,1,4\nA,1,6"),
            csv.replace("A,0,4\nA,2,6", "A,0,6\nA,2,4"),
            csv.replace("B,1,9\nB,1,9", "B,1.000000000000000001,9\nB,.999999999999999999,9"),
            csv + "\nB,1,9",
        ]
        self.accepted_inputs([(dict(A, csv=csv), dict(B, csv=other)) for other in others])

    def test_block_partial_csv_pastes_but_allow_ordinary_mentions(self):
        bad = []
        for header in ("group,score", 'score,"group"', 'x, " group " ,y', "x, group ,y"):
            text = "Note\r\n" + header + "\r\n \r\nX,987654\r\n"
            bad.extend([(dict(A, notes=text), B), (A, dict(B, notes=text))])
        self.rejected_inputs(bad)
        self.accepted_inputs([(dict(A, notes=text), B) for text in (
            "group\nA,1", "group,score\nSummary\nA,1", "A group, B group\nC, D",
            "grouping,score\nA,1", "Group,score\nA,1", "A, B\nscore,group",
        )])

    def test_byte_line_and_code_point_boundaries(self):
        quote = "🚲" * 4
        a = dict(A, notes="\n" * 199 + quote + "x" * (8192 - 199 - len(quote.encode())))
        proposal = json.loads(RAW)
        proposal["a"].update(line=200, quote=quote)
        proposal["question"] = "🚲" * 400
        proposal["mechanism"] = 'Escapes "x": 1.0 and \\ are text.'
        raw = json.dumps(proposal, ensure_ascii=False)
        padded = raw + " " * (16384 - len(raw.encode()))
        self.compare([[a, B, padded, "zh"]])
        stop, overflow = browser("check", [[a, B, "{}"], [a, B, padded + " "]])
        self.assertIsNone(stop["value"])
        self.assertIsNone(bridge.parse("{}"))
        self.assertIn("error", overflow)
        self.assertRaises(ValueError, bridge.parse, padded + " ")

    def test_reject_bad_citations_tests_and_duplicate_keys(self):
        item = json.loads(RAW)
        raw = json.dumps(item)
        fence = chr(96) * 3
        bad = ["[]", "null", raw + "{}", f"{fence}json\n{raw}\n{fence}",
               '{"question":"duplicate",' + raw[1:],
               raw.replace('"metric":', '"metr\\u0069c":"duplicate","metric":', 1),
               raw.replace('"line": 1', '"line": 1e0', 1)]
        bad.extend(json.dumps(dict(item, **patch)) for patch in [
            {"mechanism": " "}, {"question": "two\nlines"}, {"falsifier": "x" * 401},
            {"status": "measured"}, {"a": []}, {"b": None},
        ])
        for key in "ab":
            side = item[key]
            test = side["test"]
            patches = [{"line": value} for value in (0, 1.0, True, 2, 999)]
            patches.extend([{"quote": side["quote"][:3]}, {"quote": "invented"}, {"result": {}}])
            patches.extend({"test": dict(test, **patch)} for patch in [
                {"metric": "unknown"}, {"left": test["right"]}, {"right": ["x"]},
                {"relation": "eq"}, {"extra": "x"},
            ])
            bad.extend(json.dumps({**item, key: dict(side, **patch)}) for patch in patches)
        sides = prepare(A, B)
        replies = browser("check", [[A, B, raw, "zh"] for raw in bad])
        for raw, reply in zip(bad, replies, strict=True):
            with self.subTest(proposal=raw):
                with self.assertRaises(ValueError):
                    bridge.check(sides, bridge.parse(raw), "Test")
                self.assertRegex(reply["error"], "[\u4e00-\u9fff]")
