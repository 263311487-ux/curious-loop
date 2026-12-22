"""Check how directory exploration revisits earlier evidence."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import call as invocation, patch

from test_cli import call
from test_explore_cli import FIXED, GROUPS, GUIDE, MISSING, PAIRS


class ExploreMemory(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "project"
        self.folder.mkdir()
        self.memory = ("--memory", Path(temp.name) / "notebook")

    def add(self, name, text):
        with (self.folder / name).open("x", encoding="utf8") as stream:
            stream.write(text)

    def events(self, *args):
        code, out, err = call("explore", self.folder, *self.memory, "--json", *args)
        self.assertEqual((code, err), (0, ""))
        return [json.loads(line) for line in out.splitlines()]

    def event(self, *args):
        row, = self.events(*args)
        return row

    def test_checks_rescan_between_passes_and_emit_quiet_json(self):
        self.add("README.md", GUIDE)
        additions = iter([("package.json", MISSING), ("pairs.csv", PAIRS)])
        with patch("curious.explore.time.sleep", side_effect=lambda _: self.add(*next(additions))) as wait:
            events = self.events("--checks", "3", "--interval", "5")
        self.assertEqual(wait.call_args_list, [invocation(5), invocation(5)])
        self.assertEqual([row["pass"] for row in events], [1, 2, 3])
        self.assertEqual([row["action"] for row in events], ["quiet", "report", "report"])
        self.assertIsNone(events[0]["receipt"])
        self.assertEqual([row["receipt"]["kind"] for row in events[1:]], ["missing-script", "paired"])

    def test_paired_ignores_order_then_links_recovery_and_recurrence(self):
        self.add("pairs.csv", PAIRS)
        first = self.event()["receipt"]
        header, loss, gain = PAIRS.splitlines()
        reordered = "\n".join([header, gain, loss]) + "\n"
        recovered = PAIRS.replace("one,api,1,0", "one,api,1,1")
        with patch("curious.scope.read", return_value=reordered):
            self.assertEqual(self.event()["action"], "quiet")
        with patch("curious.scope.read", return_value=recovered):
            fixed = self.event()["receipt"]
        again = self.event()["receipt"]
        self.assertEqual([row["comparison"]["lost"] for row in (first, fixed, again)], [1, 0, 1])
        self.assertEqual((fixed["parent"], again["parent"]), (first["id"], fixed["id"]))
        self.assertNotEqual(again["id"], first["id"])
        self.assertEqual(self.event()["action"], "quiet")

    def test_unchanged_reversal_does_not_create_a_follow_up(self):
        self.add("groups.csv", GROUPS)
        self.assertEqual(self.event()["receipt"]["kind"], "reversal")
        repeat = self.event()
        self.assertEqual((repeat["action"], repeat["receipt"]), ("quiet", None))

    def test_git_error_preserves_the_working_pair_and_other_findings_skip_git(self):
        self.add("README.md", GUIDE)
        self.add("package.json", MISSING)
        self.add("pairs.csv", PAIRS)
        with patch("curious.trace.investigate", side_effect=OSError("Git unavailable")) as trace:
            first = self.event("--trace")
            second = self.event("--trace")
            quiet = self.event("--trace")
        trace.assert_called_once_with(self.folder, depth=20, script="check")
        self.assertEqual(first["trace"]["status"], "unavailable")
        self.assertEqual((first["receipt"]["kind"], first["receipt"]["source"]),
                         ("missing-script", "README.md:2"))
        self.assertEqual(second["receipt"]["kind"], "paired")
        self.assertEqual(quiet["action"], "quiet")
        self.assertNotIn("trace", second)
        self.assertNotIn("trace", quiet)

    def test_explicit_run_cannot_clear_a_directory_finding_with_same_named_files(self):
        self.add("README.md", GUIDE)
        self.add("package.json", MISSING)
        first = self.event()["receipt"]
        other = self.folder.parent / "other"
        other.mkdir()
        guide, manifest = other / "README.md", other / "package.json"
        guide.write_text(GUIDE, encoding="utf8")
        manifest.write_text(FIXED, encoding="utf8")
        code, out, err = call("run", "--notes", guide, "--manifest", manifest, *self.memory, "--json")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(json.loads(out), [])
        self.assertEqual(self.event()["action"], "quiet")
        with patch("curious.scope.read", side_effect=lambda p: FIXED if p.name == "package.json" else GUIDE):
            revised = self.event()["receipt"]
        self.assertEqual((revised["kind"], revised["parent"]), ("recheck", first["id"]))
