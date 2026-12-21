"""Check the offline handoff and the foreground loop with two saved predictions."""

from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from curious import engine
from test_cli import call


EXAMPLES = Path("examples")
NOTES = ("--notes", EXAMPLES / "bakery.md", "--notes", EXAMPLES / "photos.md")
TABLE = ("--table", EXAMPLES / "bakery.csv")
SECOND = EXAMPLES / "photos.csv"
BOTH = (*NOTES, *TABLE, "--second-table", SECOND)


class BridgeIntegration(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.book = self.root / "memory"
        self.memory = ("--memory", self.book)

    def test_export_stands_alone_and_only_creates_new_files(self):
        target = self.root / "offline.html"
        for extra in (("--json",), self.memory, NOTES, ("--alternate",)):
            self.assertEqual(call("bridge", "--html", target, *extra)[0], 2)
            self.assertFalse(target.exists())
        self.assertEqual(call("bridge", "--html", self.root / "wrong.txt")[0], 2)
        self.assertEqual(call("bridge", "--html", target)[0], 0)
        page = target.read_bytes()
        self.assertNotIn(b"\r", page)
        html = page.decode()
        self.assertIn("default-src 'none'", html)
        self.assertNotRegex(html, r"<script\b[^>]*\bsrc=")
        files = ("lab/lab-core.js", "bridge/bridge-core.js", "bridge/bridge.js")
        sources = re.findall(r"<script>(.*?)</script>", html, re.S)
        self.assertEqual(sources, [Path("curious", name).read_text(encoding="utf-8-sig") for name in files])
        hashes = [b64encode(sha256(s.encode()).digest()).decode() for s in sources]
        policy = re.search(r"script-src ([^;]+);", html)[1]
        self.assertEqual(policy.split(), [f"'sha256-{digest}'" for digest in hashes])
        self.assertEqual(call("bridge", "--html", target)[0], 2)
        self.assertEqual(target.read_bytes(), page)

    def test_bundle_is_the_public_example_and_weak_match_stays_quiet(self):
        en = json.loads(Path("curious/data/bridge.json").read_text(encoding="utf8"))["en"]
        for name, source in (("bakery.md", en["a"]["notes"]), ("photos.md", en["b"]["notes"]),
                             ("bakery.csv", en["a"]["csv"]), ("photos.csv", en["b"]["csv"]),
                             ("revised/photos.csv", en["alternative"]), ("batch.proposal.json", en["proposal"])):
            self.assertEqual(source, (EXAMPLES / name).read_text(encoding="utf8"))
        code, out, err = call("connect", NOTES[1], NOTES[3], "--json")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(json.loads(out)["reason"], "weak")
        self.assertIsNone(json.loads(out)["receipt"])

    def test_paired_pass_supersedes_follow_up_and_remembers_the_change(self):
        code, out, err = call("bridge", *NOTES, *TABLE, "--table", SECOND, *self.memory, "--json",
                              "--proposal", EXAMPLES / "batch.proposal.json")
        self.assertEqual((code, err), (0, ""))
        old, = json.loads(out)
        self.assertEqual(call("record", old["id"], *self.memory, "--result", "Read",
                              "--evidence", "First run", "--follow-up", "Check old result?")[0], 0)
        revised = (EXAMPLES / "revised/photos.csv").read_text(encoding="utf8")
        read = engine.read
        with patch("curious.engine.read", side_effect=lambda p: revised if p == SECOND else read(p)) as reads, \
                patch("curious.pulse.time.sleep") as pause, patch("curious.ollama.propose") as model:
            code, out, err = call("pulse", *BOTH, *self.memory, "--explain", "--json",
                                  "--checks", "2", "--interval", "5")
            self.assertEqual((code, err), (0, ""))
            for path in BOTH[1::2]:
                self.assertEqual(sum(args[0] == path for args, _ in reads.call_args_list), 2)
            pause.assert_called_once_with(5)
            model.assert_not_called()
            first, second = map(json.loads, out.splitlines())
            self.assertIn("changed the verdict", first["reason"])
            self.assertEqual(first["receipt"]["status"], "measured")
            self.assertEqual(first["receipt"]["parent"], old["id"])
            self.assertEqual(second["action"], "quiet")
            self.assertEqual(call("pulse", *BOTH, *self.memory), (0, "", ""))
            self.assertEqual(call("run", *self.memory, "--quiet"), (0, "", ""))
        again = json.loads(call("pulse", *BOTH, *self.memory, "--json")[1])["receipt"]
        self.assertEqual(again["status"], "counterexample")
        self.assertEqual(again["parent"], first["receipt"]["id"])
        journal = self.root / "journal.html"
        self.assertEqual(call("history", *self.memory, "--html", journal)[0], 0)
        page = journal.read_text(encoding="utf8")
        for text in ("bakery.md:1", "photos.md:1", "cover_first 2", "cover_first 5"):
            self.assertIn(text, page)

    def test_pulse_rejects_ambiguous_pairs_before_creating_memory(self):
        second = ("--second-table", SECOND)
        with patch("curious.ollama.propose") as model:
            for bad in (("--demo", *second), (*NOTES, *second), (*NOTES[:2], *TABLE, *second),
                        (*BOTH, "--ollama", "test"), (*BOTH[:-1], TABLE[1]),
                        (*BOTH, "--notes", EXAMPLES / "notes.md")):
                with self.subTest(bad=bad):
                    self.assertEqual(call("pulse", *bad, *self.memory)[0], 2)
            self.assertEqual(call("pulse", "--demo", *second)[0], 2)
            self.assertFalse(self.book.exists())
            model.assert_not_called()
