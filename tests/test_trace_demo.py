"""Keep the installed offline trace in sync with the public browser records."""

import json
import subprocess
import sys
import unittest
from unittest.mock import patch

from curious import trace
from tools.verify_scripts import snapshots


class OfflineTrace(unittest.TestCase):
    def test_demo_matches_the_pinned_pair_without_git(self):
        before, change, _ = snapshots()
        with patch("curious.trace.subprocess.run", side_effect=AssertionError("unexpected Git call")):
            row = trace.demo()
        self.assertEqual(row["demo"], "clean-css")
        self.assertEqual((row["reason"], row["steps"]), ("definition-removed", 1))
        self.assertTrue(row["readme_unchanged"])
        self.assertEqual(row["added_scripts"], ["lint"])
        self.assertEqual(row["start"], row["child"])
        for key, data in (("parent", before), ("child", change)):
            line = data["firstLine"] + data["commands"].index("npm run " + row["script"])
            self.assertEqual(row[key], dict(commit=data["revision"], version=data["version"],
                                            line=line, declared=row["script"] in data["names"]))

    def test_demo_flags_are_explicit(self):
        def cli(*args):
            return subprocess.run(
                [sys.executable, "-B", "-m", "curious", "trace", *args],
                capture_output=True, timeout=15,
            )

        self.assertEqual(json.loads(cli("--demo", "--json").stdout), trace.demo())
        self.assertIn(b"DEMO", cli("--demo").stdout)
        for args in ((), ("--demo", "."), ("--demo", "--rev", "HEAD"),
                     ("--demo", "--depth", "1"), ("--demo", "--script", "check")):
            with self.subTest(args=args):
                self.assertEqual(cli(*args).returncode, 2)
