"""Run directory discovery through the CLI with small, local fixtures."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from test_cli import call


GUIDE = "Setup\nTry \x60npm run check\x60.\n"
MISSING = '{"scripts":{"test":"echo hello"}}'
FIXED = '{"scripts":{"check":"echo hello"}}'
PAIRS = "task,group,before,after\none,api,1,0\ntwo,api,0,1\n"
GROUPS = "variant,group,successes,trials\nA,easy,81,90\nA,hard,2,10\nB,easy,10,10\nB,hard,27,90\n"


class ExploreCLI(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "project"
        self.folder.mkdir()
        self.memory = ("--memory", Path(temp.name) / "private")

    def put(self, name, content):
        path = self.folder / name
        path.write_text(content, encoding="utf8")
        return path

    def event(self, *args):
        code, out, err = call("explore", self.folder, "--json", *args)
        self.assertEqual((code, err), (0, ""))
        return json.loads(out)

    def test_requires_an_explicit_folder(self):
        try:
            code, _, _ = call("explore")
        except SystemExit as exc:
            code = exc.code
        self.assertEqual(code, 2)

    def test_list_only_inspects_names(self):
        self.put("README.md", GUIDE)
        self.put("package.json", MISSING)
        self.put("pairs.csv", PAIRS)
        with patch("curious.scope.read", side_effect=AssertionError("Read on --list")):
            result = self.event("--list")
        self.assertCountEqual(result["files"], ["README.md", "package.json", "pairs.csv"])
        self.assertEqual(set(self.folder.parent.iterdir()), {self.folder})

    def test_follow_up_chain_needs_current_root_evidence(self):
        self.put("README.md", GUIDE)
        manifest = self.put("package.json", MISSING)
        item = self.event(*self.memory)["receipt"]
        for question in ("Which package?", "Which files?"):
            result = call("record", item["id"], *self.memory, "--result", "Issue reproduced",
                          "--evidence", "See the README", "--follow-up", question)
            self.assertEqual(result[0], 0)
            child = self.event(*self.memory)["receipt"]
            self.assertEqual((child["parent"], child["question"]), (item["id"], question))
            item = child
        result = call("record", item["id"], *self.memory, "--result", "Another check",
                      "--evidence", "Name still missing", "--follow-up", "What changed?")
        self.assertEqual(result[0], 0)
        manifest.write_text(FIXED, encoding="utf8")
        self.assertEqual(self.event(*self.memory)["receipt"]["kind"], "recheck")
        self.assertEqual(self.event(*self.memory)["action"], "quiet")

    def test_without_memory_reports_again_and_writes_nothing(self):
        self.put("README.md", GUIDE)
        self.put("package.json", MISSING)
        for _ in range(2):
            row = self.event()
            self.assertCountEqual(row["files"], ["README.md", "package.json"])
            self.assertEqual(row["action"], "report")
            self.assertEqual(row["receipt"]["kind"], "missing-script")
            self.assertEqual(row["receipt"]["source"], "README.md:2")
        self.assertCountEqual([p.name for p in self.folder.parent.rglob("*")],
                              ["project", "README.md", "package.json"])

    def test_one_new_receipt_per_pass_in_priority_order(self):
        self.put("README.md", GUIDE)
        self.put("package.json", MISSING)
        self.put("groups.csv", GROUPS)
        self.put("pairs.csv", PAIRS)
        self.put("bakery.md", "Reducing batch size cuts delivery time at the bakery.")
        self.put("printer.md", "A smaller batch size reduces queue time on the printer.")
        self.put("todo.md", "- [ ] Verify receipts")
        for kind in ("missing-script", "paired", "reversal", "connection", "question"):
            row = self.event(*self.memory)
            self.assertEqual(row["action"], "report")
            self.assertEqual(row["receipt"]["kind"], kind)
        final = self.event(*self.memory)
        self.assertEqual((final["action"], final["receipt"]), ("quiet", None))
        self.assertEqual(call("explore", self.folder, *self.memory), (0, "", ""))

    def test_missing_manifest_is_not_a_fix_and_recurrence_is_new(self):
        self.put("README.md", GUIDE)
        manifest = self.put("package.json", MISSING)
        first = self.event(*self.memory)["receipt"]
        manifest.unlink()
        self.assertEqual(self.event(*self.memory)["action"], "quiet")
        self.put("package.json", FIXED)
        self.put("pairs.csv", PAIRS)
        fixed = self.event(*self.memory)["receipt"]
        self.assertEqual((fixed["kind"], fixed["parent"]), ("recheck", first["id"]))
        self.put("package.json", MISSING)
        again = self.event(*self.memory)["receipt"]
        self.assertEqual((again["kind"], again["parent"]), ("missing-script", fixed["id"]))
        self.assertNotEqual(again["id"], first["id"])

    def test_equal_filenames_in_different_folders_do_not_share_findings(self):
        for name in ("first", "second"):
            self.folder = self.folder.parent / name
            self.folder.mkdir()
            self.put("README.md", GUIDE)
            self.put("package.json", MISSING)
            self.assertEqual(self.event(*self.memory)["action"], "report")
            self.assertEqual(self.event(*self.memory)["action"], "quiet")

    def test_weak_overlap_unrelated_csv_and_non_readme_are_quiet(self):
        self.put("notes.md", GUIDE + "We revised the pricing table on Monday.")
        self.put("garden.md", "The greenhouse received water on Monday.")
        self.put("package.json", MISSING)
        self.put("other.csv", "x,y\n1,2\n")
        self.assertEqual(call("explore", self.folder), (0, "", ""))
        code, out, err = call("explore", self.folder, "--explain")
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(out.strip())
