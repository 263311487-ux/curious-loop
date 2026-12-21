"""Screen weak overlaps while preserving existing notebook entries."""

from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from curious import engine, lab_export, wander
from test_cli import call


SAMPLES = ("cases", "holdout", "test")
CALENDAR = ("We revised the pricing table on Monday.", "The greenhouse received water on Monday.")
BATCH = ("Reducing batch size cuts delivery time at the bakery.",
         "A smaller batch size reduces queue time on the printer.")


def compare(a, b, **kwargs):
    return wander.compare({"a.md": a, "b.md": b}, **kwargs)


class Connections(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_signals_and_compound_terms(self):
        for pair, term, reason in [
            (BATCH, "batch size", "change"),
            (CALENDAR, "monday", "weak"),
            (("周五整理了客服工单。", "周五给新盆栽浇水。"), "周五", "weak"),
            (("车间里，减少批量大小后成品更快。", "批量大小降低，等待也缩短。"), "批量大小", "change"),
            (("Delay at the station.", "A " + chr(96) + "delay" + chr(96) + " in broadcast."), "delay", "marked"),
            (("Thickness at 2 mm.", "Thickness of 4 mm."), "thickness", "change"),
            (("Birds near the lake.", "The kitchen is closed."), None, "none"),
            (("A rise in speed. Planning resumes.", "Planning at a lower cost."), "planning", "weak"),
            (("Increases " + "x" * 50 + " pressure", "Lower pressure."), "pressure", "weak"),
            (("# Monday\nClosed.", "Monday delivery."), None, "none"),
            (("Wind grew.", "Wind grew."), None, "none"),
        ]:
            with self.subTest(pair=pair):
                result = compare(*pair)
                self.assertEqual((result["term"], result["reason"]), (term, reason))
                self.assertEqual(bool(result["receipt"]), reason in ("marked", "change"))
                self.assertEqual(bool(compare(*pair, loose=True)["receipt"]), bool(term))
                if result["receipt"]:
                    self.assertEqual(result["receipt"]["status"], "open")

    def test_better_mention_has_precise_line_reference(self):
        a = "I noted the buffer size.\n" + BATCH[0].replace("batch", "buffer")
        result = compare(a, BATCH[1].replace("batch", "buffer"))
        self.assertEqual(result["term"], "buffer size")
        self.assertEqual(result["passages"][0]["line"], 2)
        self.assertEqual(result["passages"][0]["file"], "a.md")
        self.assertEqual(result["receipt"]["steps"][0]["label"], "a.md:2")

    def test_loose_pulse_does_not_duplicate_a_saved_question(self):
        a, b = (self.root / name for name in ("a.md", "b.md"))
        for path, text in zip((a, b), CALENDAR):
            path.write_text(text, encoding="utf8")
        code, out, err = call("connect", a, b, "--json")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(json.loads(out)["reason"], "weak")
        self.assertEqual(json.loads(call("connect", b, a, "--json")[1]), json.loads(out))
        self.assertIn("QUIET", call("connect", a, b)[1])
        self.assertIn("[OPEN]", call("connect", a, b, "--loose")[1])
        self.assertEqual(len(list(self.root.iterdir())), 2)
        book = self.root / "notes"
        pulse = ("pulse", "--notes", a, "--notes", b, "--memory", book, "--json")
        self.assertEqual(call(*pulse), (0, "", ""))
        quiet = json.loads(call(*pulse, "--explain")[1])
        self.assertEqual(quiet["weak_pairs_held"], 1)
        self.assertIn("--loose", quiet["reason"])
        self.assertNotIn("monday", json.dumps(quiet).lower())
        self.assertEqual(list(book.iterdir()), [])
        loose = json.loads(call(*pulse, "--loose")[1])
        self.assertEqual(loose["receipt"]["status"], "open")
        self.assertEqual(call(*pulse, "--loose"), (0, "", ""))
        self.assertEqual(call(*pulse), (0, "", ""))

    def test_existing_studio_receipt_remains_compatible(self):
        paths = [Path("examples", f + ".md") for f in ("studio", "greenhouse")]
        old, = wander.across({path.name: engine.read(path) for path in paths})
        saved, = engine.select([old], 1, engine.Notebook(self.root))
        self.assertEqual(saved["id"], "86228c1adb13c064448e")
        self.assertEqual(call("pulse", "--notes", paths[0], "--notes", paths[1],
                              "--memory", self.root), (0, "", ""))
        result = json.loads(call("connect", *paths, "--json")[1])
        self.assertEqual(engine.identify(result["receipt"]), saved["id"])

    def test_strong_clue_beats_longer_incidental_overlap(self):
        a = "Internationalization. " + BATCH[0]
        b = "Internationalization for books. " + BATCH[1]
        self.assertEqual(compare(a, b)["term"], "batch size")
        self.assertEqual(compare(a, b, loose=True)["term"], "batch size")
        self.assertEqual(wander.across({"a": a, "b": b, "c": "New batch size."}, focused=True), [])

    def test_export_offline_content_policy_and_file_guards(self):
        target = self.root / "notes.html"
        code, _, err = call("connect", "--html", target)
        self.assertEqual(code, 0, err)
        page = target.read_bytes().decode()
        self.assertEqual(page, lab_export.render("connect"))
        self.assertNotIn("<script src", page)
        self.assertIn("default-src 'none'", page)
        sources = re.findall(r"<script>(.*?)</script>", page, re.S)
        self.assertEqual(len(sources), 2)
        hashes = [b64encode(sha256(body.encode()).digest()).decode() for body in sources]
        self.assertEqual(re.search(r"script-src ([^;]+);", page)[1].split(),
                         [f"'sha256-{digest}'" for digest in hashes])
        self.assertEqual(call("connect", "--html", target)[0], 2)
        self.assertEqual(target.read_bytes(), page.encode())
        self.assertRaises(ValueError, lab_export.render, "unlisted")

    def test_rejects_ambiguous_inputs_and_incompatible_flags(self):
        target = self.root / "x.html"
        for args in ((), ("a",), ("a.md", "A.md"), ("a", "b", "c"),
                     ("--html", target, "--loose"), ("--html", target, "--json"),
                     ("a", "b", "--html", target), ("--html", self.root / "x.md")):
            with self.subTest(args=args):
                self.assertEqual(call("connect", *args)[0], 2)
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertRaises(ValueError, wander.compare, {"a": "", "b": "", "c": ""})

    def test_rule_vocabulary_is_shared(self):
        js = Path("curious/connect/connect-core.js").read_text(encoding="utf8")
        rules = json.loads(Path("curious/data/signals.json").read_text(encoding="utf8"))
        self.assertEqual(json.JSONDecoder().raw_decode(js.split("const words = ", 1)[1])[0], rules)

    @skipUnless(shutil.which("node"), "Node is optional for browser parity checks")
    def test_browser_and_cli_match_on_all_bilingual_pairs(self):
        pairs = [CALENDAR, BATCH, ("# Heading\n\n" + BATCH[0], BATCH[1]),
                 ("~~~\n" + BATCH[0] + "\n~~~", BATCH[1]), ("", ""),
                 ("# Same\nRepeat exactly.", "# Same\nRepeat exactly.")]
        for name in SAMPLES:
            examples = json.loads(Path("examples", f"connection-{name}.json").read_text(encoding="utf8"))
            pairs.extend((row["left"], row["right"]) for row in examples)
        script = """
require('./curious/connect/connect-core.js')
const assert = require('node:assert/strict')
const {compare} = globalThis.CuriousConnect
assert.throws(()=>compare("x".repeat(8193),""))
assert.throws(()=>compare("","字".repeat(2731)))
assert.doesNotThrow(()=>compare("x".repeat(8192),""))
const pairs = JSON.parse(require('fs').readFileSync(0, 'utf8'))
console.log(JSON.stringify(pairs.map(([a,b])=>compare(a,b))))
"""
        output = subprocess.check_output(["node", "-e", script], input=json.dumps(pairs),
                                         encoding="utf8", timeout=20)
        for pair, actual in zip(pairs, json.loads(output), strict=True):
            result = compare(*pair)
            with self.subTest(pair=pair):
                self.assertEqual(actual["term"], result["term"])
                self.assertEqual(actual["reason"], result["reason"])
                self.assertEqual(actual["open"], bool(result["receipt"]))
                self.assertEqual(actual["passages"], [{"line": h["line"], "text": h["text"]}
                                                      for h in result["passages"]])
