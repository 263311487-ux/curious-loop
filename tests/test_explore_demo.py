"""The offline replay and the CLI must report the same public evidence."""

from base64 import b64encode
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
from unittest import TestCase
from unittest.mock import patch

from curious import docs_probe, explore, paired
from test_cli import call
from test_explore_cli import FIXED, GROUPS, GUIDE, MISSING, PAIRS
from tools import build_explore, verify_scripts


class ExploreReplay(TestCase):
    def test_order_and_parentage_depend_on_when_the_example_changes(self):
        branches = build_explore.records()
        expected = {
            "early": (2, ["missing-script", "recheck", "paired", None]),
            "later": (3, ["missing-script", "paired", "recheck", None]),
            "same": (None, ["missing-script", "paired", None]),
        }
        self.assertEqual(branches.keys(), expected.keys())
        for key, (change, kinds) in expected.items():
            with self.subTest(branch=key):
                events = branches[key]
                first = events[0]["receipt"]
                for n, (event, kind) in enumerate(zip(events, kinds, strict=True), 1):
                    self.assertTrue(event["demo"])
                    self.assertEqual(event["pass"], n)
                    self.assertIs(event["edited"], n == change)
                    self.assertCountEqual(event["files"], ["README.md", "package.json", "swebench.csv"])
                    receipt = event["receipt"]
                    if kind is None:
                        self.assertEqual(event["action"], "quiet")
                        self.assertIsNone(receipt)
                        continue
                    self.assertEqual((event["action"], receipt["kind"]), ("report", kind))
                    self.assertEqual(receipt["folder"], "public-demo")
                    self.assertNotIn("saved_at", receipt)
                    if kind == "recheck":
                        self.assertEqual(receipt["parent"], first["id"])
                        self.assertEqual(receipt["prior_evidence"], first["evidence"])
                    else:
                        self.assertNotIn("parent", receipt)

    def test_demo_inputs_match_the_public_sources_and_only_one_name_changes(self):
        snapshot = verify_scripts.snapshots()[-1]
        self.assertEqual(snapshot["revision"], "1f0692ee48a68404e9c7f2764d95b863a891f17b")
        examples = {command.removeprefix("npm run "): snapshot["firstLine"] + i
                    for i, command in enumerate(snapshot["commands"])}
        table = Path("curious/data/swebench.csv").read_text(encoding="utf8")
        records = []
        original = explore._candidates

        def capture(inputs):
            records.append(inputs.copy())
            return original(inputs)

        with patch.object(explore, "_candidates", side_effect=capture):
            events = list(explore.demo())
        first, second, edited, last = records
        self.assertEqual(first, second)
        self.assertEqual(edited, last)
        self.assertEqual(docs_probe.inspect_scripts(first["README.md"], first["package.json"]),
                         (examples, snapshot["names"]))
        self.assertEqual(edited, {**first, "README.md": first["README.md"].replace("npm run check", "npm run lint", 1)})
        self.assertEqual(first["swebench.csv"], table)
        missing, result = (event["receipt"] for event in events[:2])
        self.assertEqual((missing["script"], missing["source"]), ("check", "README.md:960"))
        counts = result["comparison"]
        measured = paired.analyze(table)
        self.assertEqual(counts, {k: v for k, v in measured.items() if k not in ("groups", "changes")})
        self.assertEqual((counts["total"], counts["gained"], counts["lost"], counts["net"]), (500, 34, 20, 14))

    def test_cli_demo_matches_default_branch_without_scanning_or_saving(self):
        with patch.object(explore.scope, "scan") as scan, patch.object(explore.engine, "Notebook") as book:
            code, out, err = call("explore", "--demo", "--json")
            self.assertEqual((code, err), (0, ""))
            events = [json.loads(line) for line in out.splitlines()]
            self.assertEqual(events, build_explore.records()["later"])
            code, out, err = call("explore", "--demo")
            self.assertEqual((code, err), (0, ""))
            self.assertIn("README.md:960", out)
            self.assertIn("QUIET", out)
            for flags in [(".",), ("--list",), ("--memory", "unused"), ("--trace",),
                          ("--checks", "2"), ("--interval", "5")]:
                with self.subTest(flags=flags):
                    self.assertEqual(call("explore", "--demo", *flags)[0], 2)
            scan.assert_not_called()
            book.assert_not_called()

    def test_offline_bundle_pins_its_only_script_and_embeds_all_three_branches(self):
        html = build_explore.build()
        self.assertNotIn("{{REPLAY}}", html)
        self.assertNotIn("<script src=", html)
        self.assertIn("default-src 'none'", html)
        payload, = re.findall(r'<template id="data">(.*?)</template>', html, re.S)
        self.assertEqual(json.loads(unescape(payload)), build_explore.records())
        script, = re.findall(r"<script>(.*?)</script>", html, re.S)
        self.assertEqual(script, Path("explore.js").read_text(encoding="utf8"))
        digest = b64encode(sha256(script.encode()).digest()).decode()
        self.assertEqual(re.search(r"script-src ([^;]+);", html)[1], f"'sha256-{digest}'")


class ExploreRegressions(TestCase):
    def test_current_review_yields_a_follow_up_but_not_after_a_fix_or_dismissal(self):
        inputs = {"README.md": GUIDE, "package.json": MISSING}
        first = explore._event(inputs, "here", [])["receipt"]
        review = {"parent": first["id"], "result": "Reproduced", "evidence": "README.md:2",
                  "outcome": "useful", "follow_up": "Which package should the guide target?"}
        child = explore._event(inputs, "here", [first], reviews=[review])["receipt"]
        self.assertEqual((child["folder"], child["parent"], child["question"]),
                         ("here", first["id"], review["follow_up"]))
        dismissed = dict(review, outcome="dismissed")
        self.assertEqual(explore._event(inputs, "here", [first], reviews=[dismissed])["action"], "quiet")
        other = explore._event(inputs, "elsewhere", [])["receipt"]
        self.assertEqual(explore._event(inputs, "elsewhere", [other], reviews=[review])["action"], "quiet")
        fixed = {**inputs, "package.json": FIXED}
        cleared = explore._event(fixed, "here", [first], reviews=[review])["receipt"]
        self.assertEqual(cleared["kind"], "recheck")
        self.assertEqual(explore._event(fixed, "here", [first, cleared], reviews=[review])["action"], "quiet")

    def test_filename_case_alone_does_not_report_again_or_hide_a_fix(self):
        for inputs in [{"README.md": GUIDE, "package.json": MISSING}, {"pairs.csv": PAIRS}, {"groups.csv": GROUPS}]:
            with self.subTest(names=list(inputs)):
                first = explore._event(inputs, "here", [])["receipt"]
                renamed = {key.swapcase(): value for key, value in inputs.items()}
                self.assertEqual(explore._event(renamed, "here", [first])["action"], "quiet")
                if "README.md" in inputs:
                    renamed["PACKAGE.JSON"] = FIXED
                    revised = explore._event(renamed, "here", [first])["receipt"]
                    self.assertEqual((revised["kind"], revised["parent"]), ("recheck", first["id"]))

    def test_blank_lines_before_group_header_do_not_block_other_checks(self):
        inputs = {"README.md": GUIDE, "package.json": MISSING, "groups.csv": "\r\n\n" + GROUPS}
        first = explore._event(inputs, "here", [])["receipt"]
        self.assertEqual(first["kind"], "missing-script")
        second = explore._event(inputs, "here", [first])["receipt"]
        self.assertEqual(second["kind"], "reversal")
        inputs["groups.csv"] = GROUPS
        self.assertEqual(explore._event(inputs, "here", [first, second])["action"], "quiet")
