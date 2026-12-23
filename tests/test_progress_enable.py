"""Exercise the optional learning-progress mode through projects and Node.js."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from curious.enable import (GOALS_START, PROGRESS_END, PROGRESS_START, block,
                            enable, installed)
from test_cli import call


class ProgressInstructions(TestCase):
    def test_opt_in_includes_goals_for_every_host(self):
        for host, name in (("codex", "AGENTS.md"), ("claude", "CLAUDE.md"), ("gemini", "GEMINI.md")):
            with self.subTest(host=host), TemporaryDirectory() as tmp:
                project = Path(tmp).resolve()
                self.assertNotIn(PROGRESS_START, enable(project, host, goals=True, preview=True))
                preview = enable(project, host, progress=True, preview=True)
                self.assertEqual(call("enable", project, "--host", host, "--progress", "--preview"),
                                 (0, preview + "\n", ""))
                self.assertEqual(preview, enable(project, host, progress=True, goals=True, preview=True))
                self.assertEqual(list(project.iterdir()), [])
                self.assertEqual((preview.count(GOALS_START), preview.count(PROGRESS_START)), (1, 1))
                self.assertLess(preview.index(GOALS_START), preview.index(PROGRESS_START))
                for phrase in ('"progress":true', "192 distinct events", "0.05", "fixed", "Never change settings"):
                    self.assertIn(phrase, preview)
                enable(project, host, progress=True)
                target = project / name
                original = target.read_bytes()
                self.assertEqual(installed(original.decode()), {"basic", "goals", "progress"})
                for options in ({}, dict(goals=True), dict(progress=True)):
                    self.assertIn("Already enabled", enable(project, host, **options))
                self.assertEqual(original, target.read_bytes())

    def test_append_only_progress_to_earlier_goals_with_backup(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            project = root / "project"
            project.mkdir()
            enable(project, goals=True, calibrate=True)
            target = project / "AGENTS.md"
            original = target.read_bytes()
            extra = block("progress.md", PROGRESS_START, PROGRESS_END)
            self.assertTrue(enable(project, progress=True, preview=True).endswith(extra))
            with self.assertRaisesRegex(ValueError, "backup-dir"):
                enable(project, progress=True)
            self.assertEqual(original, target.read_bytes())
            enable(project, progress=True, backup_dir=root)
            saved, = root.glob("AGENTS.md.*.bak")
            self.assertEqual(saved.read_bytes(), original)
            self.assertEqual(target.read_bytes(), original + b"\n\n" + extra.encode())
            self.assertEqual(installed(target.read_text(encoding="utf8")),
                             {"basic", "goals", "progress", "trail", "calibrate"})

    def test_reject_unpaired_edited_and_duplicate_blocks(self):
        extra = block("progress.md", PROGRESS_START, PROGRESS_END)
        with TemporaryDirectory() as tmp:
            base = enable(Path(tmp).resolve(), goals=True, preview=True)
        for text in (block() + extra, base + PROGRESS_START, base + PROGRESS_END,
                     base + extra.replace("curiosity_goals", "edited"), base + extra * 2):
            with self.assertRaisesRegex(ValueError, "Review it manually"):
                installed(text)

    @skipUnless(shutil.which("node"), "Node is optional for adapter parity checks")
    def test_node_preserves_profile_and_cost(self):
        from curious.goals import goals
        from curious.progress import simulated

        # Use this checkout's CLI under the same interpreter as the test runner.
        script = """
import assert from 'node:assert/strict'
import childProcess from 'node:child_process'
import { readFileSync } from 'node:fs'
import { syncBuiltinESMExports } from 'node:module'
const { executable, requests } = JSON.parse(readFileSync(0, 'utf8'))
const { spawnSync } = childProcess
childProcess.spawnSync = (file, args, options) => {
  assert.equal(file, executable)
  assert.deepEqual(args, ['goals'])
  assert.equal(options.shell, false)
  return spawnSync(file, ['-B', '-X', 'utf8', '-m', 'curious', ...args], options)
}
syncBuiltinESMExports()
const { curiosityGoals } = await import('./examples/drive.mjs')
assert.throws(() => curiosityGoals({events: [], cost: 0.05}, executable))
console.log(JSON.stringify(requests.map(req => curiosityGoals(req, executable))))
"""
        events = simulated("shift")
        requests = [dict(events=events[:256], progress=True), dict(events=events, progress=True, cost=1)]
        payload = json.dumps(dict(executable=sys.executable, requests=requests))
        output = subprocess.check_output(["node", "--input-type=module", "-e", script],
                                         input=payload, encoding="utf8", timeout=30)
        result = json.loads(output)
        self.assertEqual(result, [goals(**r) for r in requests])
        self.assertIn("profile", result[0])
        self.assertTrue(result[0]["updates"])
        self.assertEqual(result[1]["updates"], [])
