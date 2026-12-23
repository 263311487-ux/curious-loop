"""Check the opt-in next-event routine and the Node host adapter."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from curious.enable import GOALS_END, GOALS_START, block, enable, installed
from test_cli import call


class GoalInstructions(TestCase):
    def test_preview_and_install_for_each_host(self):
        for host, name in (("codex", "AGENTS.md"), ("claude", "CLAUDE.md"), ("gemini", "GEMINI.md")):
            with self.subTest(host=host), TemporaryDirectory() as tmp:
                project = Path(tmp).resolve()
                self.assertNotIn(GOALS_START, enable(project, host, preview=True))
                preview = enable(project, host, goals=True, preview=True)
                self.assertEqual(call("enable", project, "--host", host, "--goals", "--preview"),
                                 (0, preview + "\n", ""))
                for phrase in ("curiosity_goals", "curious-loop goals", "complete prefix", "(action, at)",
                               "64 distinct events", "store no history", "Never seek more data",
                               "personal or sensitive data", "Never infer causation"):
                    self.assertIn(phrase, preview)
                self.assertEqual(list(project.iterdir()), [])
                enable(project, host, goals=True)
                target = project / name
                original = target.read_bytes()
                self.assertIn(original.decode(), preview)
                self.assertEqual(installed(original.decode()), {"basic", "goals"})
                self.assertIn("Already enabled", enable(project, host, goals=True))
                self.assertEqual(target.read_bytes(), original)
                self.assertEqual(list(project.iterdir()), [target])

    def test_append_to_an_older_project_only_after_verified_backup(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            project = root / "project"
            project.mkdir()
            enable(project, notice=True, drive=True, watch=True, gap=True, calibrate=True)
            target = project / "AGENTS.md"
            original = target.read_bytes()
            self.assertNotIn(GOALS_START.encode(), original)
            extra = block("goals.md", GOALS_START, GOALS_END)
            self.assertTrue(enable(project, goals=True, preview=True).endswith(extra))
            with self.assertRaisesRegex(ValueError, "backup-dir"):
                enable(project, goals=True)
            self.assertEqual(target.read_bytes(), original)
            enable(project, goals=True, backup_dir=root)
            saved, = root.glob("AGENTS.md.*.bak")
            self.assertEqual(saved.read_bytes(), original)
            self.assertEqual(target.read_bytes(), original + b"\n\n" + extra.encode())
            self.assertEqual(installed(target.read_text(encoding="utf8")),
                             {"basic", "notice", "drive", "watch", "gap", "trail", "calibrate", "goals"})

    def test_reject_edited_partial_duplicate_or_orphan_blocks(self):
        extra = block("goals.md", GOALS_START, GOALS_END)
        for text in (block() + extra.replace("curiosity_goals", "edited"),
                     block() + GOALS_START, block() + GOALS_END, block() + extra * 2, extra):
            with self.assertRaisesRegex(ValueError, "Review it manually"):
                installed(text)

    @skipUnless(shutil.which("node"), "Node is optional for adapter parity checks")
    def test_node_replays_both_updates_at_the_same_position(self):
        from curious.goals import goals, simulated

        # Invoke this checkout's CLI via the active interpreter, even without an installed wheel.
        script = """
import assert from 'node:assert/strict'
import childProcess from 'node:child_process'
import { readFileSync } from 'node:fs'
const { executable, events } = JSON.parse(readFileSync(0, 'utf8'))
const { spawnSync } = childProcess
childProcess.spawnSync = (file, args, options) => {
  assert.equal(file, executable)
  assert.deepEqual(args, ['goals'])
  assert.equal(options.shell, false)
  return spawnSync(file, ['-B', '-X', 'utf8', '-m', 'curious', ...args], options)
}
const { syncBuiltinESMExports } = await import('node:module')
syncBuiltinESMExports()
const { curiosityGoals } = await import('./examples/drive.mjs')
assert.throws(() => curiosityGoals({events}, 'relative'), TypeError)
assert.throws(() => curiosityGoals({events: 'x'.repeat(1024 * 1024)}, executable), RangeError)
console.log(JSON.stringify(curiosityGoals({events}, executable)))
"""
        events = simulated("switch")
        payload = json.dumps(dict(executable=sys.executable, events=events))
        output = subprocess.check_output(["node", "--input-type=module", "-e", script],
                                         input=payload, encoding="utf8", timeout=20)
        self.assertEqual(json.loads(output), goals(events))
