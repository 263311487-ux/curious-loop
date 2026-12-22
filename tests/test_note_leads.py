"""Local passage selection in the single-note browser demo."""

import json
import shutil
import subprocess
import unittest

from curious import inquiry


def find(*cases):
    probe = """
const leads = require('./curious/lab/note-leads.js')
if (globalThis.NoteLeads !== leads) throw Error('Browser and module APIs differ')
const notes = JSON.parse(require('node:fs').readFileSync(0, 'utf8'))
console.log(JSON.stringify(notes.map(leads.find)))
"""
    raw = subprocess.check_output(["node", "-e", probe], input=json.dumps(cases),
                                  encoding="utf8", timeout=10)
    return json.loads(raw)


@unittest.skipUnless(shutil.which("node"), "Node is optional for testing browser leads")
class NoteLeads(unittest.TestCase):
    def test_rank_and_quote_contrasts_unchanged(self):
        en = "The preview now opens in 1 second instead of 4, but saving still takes 9 seconds."
        zh = "预览首帧从 4 秒降到 1 秒，但用户仍然要等 9 秒才能保存。"
        notes = f"\ufeff# Notes\r\nWait time fell 20%.\r\n  {en}\n记录完成。{zh}\n{en}"
        rows, = find(notes)
        self.assertEqual(rows, [
            {"line": 3, "quote": en, "kind": "contrast"},
            {"line": 4, "quote": zh, "kind": "contrast"},
            {"line": 2, "quote": "Wait time fell 20%.", "kind": "change"},
        ])
        for row in rows:
            proposal = dict(question="What could change?", prediction="A gain",
                            falsifier="A tie", next="Repeat on a matched pair",
                            quote=row["quote"], line=row["line"])
            self.assertEqual(inquiry.parse(json.dumps(proposal), notes.splitlines(), False),
                             proposal)

    def test_bilingual_cues_in_priority_order(self):
        en, zh = find(
            "Time dropped to 1.2 s. Does this hold?\n- [ ] Test a cold start.\n"
            "It always loads.\nOrders grew because delivery was free.",
            "延迟降到 3 秒。重试有用吗？\n待验证首屏渲染。\n总是按时到达。\n因为免运费，订单增长。")
        for rows in (en, zh):
            self.assertEqual([r["kind"] for r in rows],
                             ["causal", "absolute", "open", "question", "change"])
        self.assertEqual(en[-1]["quote"], "Time dropped to 1.2 s.")
        self.assertEqual(zh[1]["quote"], "总是按时到达。")

    def test_skip_markup_and_completed_work(self):
        notes = ("## What changed?\nNot yet tested\n===\n"
                 "- [x] TODO revisit\n1. [X] 为什么没做？\n"
                 "~~~text\nAlways skip me\n~~~\n````\n```\n结果下降了 15%。\n````\n"
                 "    FIXME old code\nAnother line `TODO`.\n"
                 "TODO compare builds.\nTODO compare builds.")
        self.assertEqual(find(notes), [[
            {"quote": "TODO compare builds.", "line": 15, "kind": "open"}
        ]])

    def test_two_endpoint_changes(self):
        en, zh = find("Wait went from 4.5 seconds to 2.", "延迟从 5 秒到 2 秒。")
        for rows in (en, zh):
            self.assertEqual([r["kind"] for r in rows], ["change"])

    def test_url_and_code_do_not_extend_a_quote_into_the_next_sentence(self):
        first, second, third, fourth = find(
            "Sales rose 20% per https://example.test. Private details here.",
            "点击量提高了 20%，见 https://example.test。保密。为什么呢？",
            "Check " + chr(96) + "PRIVATE" + chr(96) + " but do not share.",
            'She said "Always ready." Private details here.')
        self.assertEqual([first, third], [[], []])
        self.assertEqual(second, [{"line": 1, "kind": "question", "quote": "为什么呢？"}])
        self.assertEqual(fourth[0]["quote"], 'She said "Always ready."')
        zh, = find('他说“点击量提高了 20%。”私人记录。')
        self.assertEqual(zh[0]["quote"], '他说“点击量提高了 20%。”')

    def test_no_cue_no_lead(self):
        cases = ["", " \n", None, "The workshop starts at 10. Four people signed up.",
                 "今天发布了 4.2 版。会议定在周四。", "A butterfly landed on my notebook.",
                 "Office hours run from 9 to 5.", "会议从 3 点到 5 点。",
                 "An example `ok. TODO check?` in code.", "More details below.", "https://example.com/TODO", "The file is not ready yet."]
        self.assertEqual(find(*cases), [[] for _ in cases])

    def test_printable_length_and_line_boundaries(self):
        exact = "🪁" * 398 + "天？"
        rows, = find("短吗？\n" + exact + "\u2028前" + exact +
                     "\u2029Will this\twork?\n" + "a" * 500 + ". Next step?")
        self.assertEqual(rows, [{"line": 2, "quote": exact, "kind": "question"},
                                {"line": 5, "quote": "Next step?", "kind": "question"}])

    def test_repeated_calls_do_not_share_state(self):
        one = "Not yet tested on an empty feed."
        first, second = find(one, one)
        self.assertEqual(first, [{"line": 1, "quote": one, "kind": "open"}])
        self.assertEqual(second, first)
