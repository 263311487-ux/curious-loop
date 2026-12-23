"""Opt-in discovery and strict Node replay of hidden outcomes."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from curious.enable import DISCOVER_END, DISCOVER_START, block, enable, installed
from test_cli import call


class DiscoverInstructions(TestCase):
    def test_standalone_for_each_project_host(self):
        for host, name in (("codex", "AGENTS.md"), ("claude", "CLAUDE.md"), ("gemini", "GEMINI.md")):
            with self.subTest(host=host), TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                for options in ({}, dict(gap=True), dict(resume=True)):
                    self.assertNotIn(DISCOVER_START, enable(root, host, preview=True, **options))
                preview = enable(root, host, discover=True, preview=True)
                self.assertEqual(call("enable", root, "--discover", "--host", host, "--preview"),
                                 (0, preview + "\n", ""))
                self.assertEqual(preview.count(DISCOVER_START), 1)
                for phrase in ("Choose at most one", "curiosity_discover", "curious-loop discover",
                               "budget grants no permission", "original records", "original budget",
                               "verified outcome", "trace", "Never install tools"):
                    self.assertIn(phrase, preview)
                self.assertEqual(list(root.iterdir()), [])
                enable(root, host, discover=True)
                target = root / name
                self.assertEqual(list(root.iterdir()), [target])
                original = target.read_bytes()
                self.assertEqual(installed(original.decode()), {"basic", "discover"})
                self.assertIn("Already enabled", enable(root, host, discover=True))
                self.assertEqual(target.read_bytes(), original)

    def test_append_to_resume_keeps_previous_instructions_and_verified_backup(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            project = root / "repo"
            project.mkdir()
            enable(project, resume=True)
            target = project / "AGENTS.md"
            original = target.read_bytes()
            extra = block("discover.md", DISCOVER_START, DISCOVER_END)
            self.assertTrue(enable(project, discover=True, preview=True).endswith(extra))
            with self.assertRaisesRegex(ValueError, "backup-dir"):
                enable(project, discover=True)
            self.assertEqual(target.read_bytes(), original)
            enable(project, discover=True, backup_dir=root)
            saved, = root.glob("AGENTS.md.*.bak")
            self.assertEqual(saved.read_bytes(), original)
            self.assertEqual(target.read_bytes(), original + b"\n\n" + extra.encode())
            self.assertEqual(installed(target.read_text(encoding="utf8")), {"basic", "resume", "discover"})

    def test_edited_duplicates_or_orphans_are_rejected(self):
        extra = block("discover.md", DISCOVER_START, DISCOVER_END)
        for text in (block() + extra.replace("curiosity_discover", "edited"), block() + DISCOVER_START,
                     block() + DISCOVER_END, block() + extra * 2, extra):
            with self.assertRaisesRegex(ValueError, "Review it manually"):
                installed(text)

    @skipUnless(shutil.which("node"), "Node is optional for adapter parity checks")
    def test_node_replays_without_revealing_or_coercing_results(self):
        from curious.discover import discover, simulated

        script = """
import assert from 'node:assert/strict'
import childProcess from 'node:child_process'
import { readFileSync } from 'node:fs'
import { syncBuiltinESMExports } from 'node:module'
const { executable, requests } = JSON.parse(readFileSync(0, 'utf8'))
const { spawnSync } = childProcess
childProcess.spawnSync = (file, args, options) => {
  assert.equal(file, executable)
  assert.deepEqual(args, ['discover'])
  assert.equal(options.shell, false)
  return spawnSync(file, ['-B', '-X', 'utf8', '-m', 'curious', ...args], options)
}
syncBuiltinESMExports()
const { curiosityDiscover } = await import('./examples/drive.mjs')
const row = {id: 'job', conditions: {cache: true}, results: {fast: null}}
const answer = {id: 'job', target: 'fast', value: false}
assert.throws(() => curiosityDiscover({records: []}, 'relative'), TypeError)
assert.throws(() => curiosityDiscover({records: [{...row, id: '雨'.repeat(700000)}]}, executable), RangeError)
for (const invalid of [
  {target: undefined}, {budget: true}, {budget: null}, {budget: 1.5}, {budget: 9}, {answers: null},
  {records: '[]'}, {records: [{...row, extra: undefined}]}, {records: [{...row, conditions: {cache: null}}]},
  {records: [{...row, results: {fast: NaN}}]}, {records: [{...row, results: {fast: undefined}}]},
  {answers: [{...answer, value: 0}]}, {answers: [{...answer, extra: undefined}]},
]) assert.throws(() => curiosityDiscover({records: [], ...invalid}, executable), TypeError)
assert.throws(() => curiosityDiscover({records: [], answers: [answer]}, executable), /discover failed/)
console.log(JSON.stringify(requests.map(req => curiosityDiscover(req, executable))))
"""
        rows = simulated()
        first = discover(rows)
        self.assertEqual(first["action"], "ask")
        answer = dict(id=first["id"], target=first["target"], value=False)
        requests = [dict(records=[]), dict(records=rows), dict(records=rows, budget=0),
                    dict(records=rows, answers=[answer]), dict(records=rows, budget=2, answers=[answer]),
                    dict(records=rows, budget=8, answers=[dict(answer, value=True)])]
        payload = json.dumps(dict(executable=sys.executable, requests=requests))
        output = subprocess.check_output(["node", "--input-type=module", "-e", script],
                                         input=payload, encoding="utf8", timeout=30)
        result = json.loads(output)
        self.assertEqual(result, [discover(**req) for req in requests])
        self.assertEqual(result[3]["action"], "stop")
        self.assertEqual(result[3]["remaining"], 0)
