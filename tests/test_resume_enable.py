"""Run the standalone resume routine through project instructions and the Node adapter."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from curious.enable import (GOALS_START, PROGRESS_START, RESUME_END, RESUME_START,
                            block, enable, installed)
from test_cli import call


class ResumeInstructions(TestCase):
    def test_opt_in_only_and_no_implicit_storage_for_each_host(self):
        for host, name in (("codex", "AGENTS.md"), ("claude", "CLAUDE.md"), ("gemini", "GEMINI.md")):
            with self.subTest(host=host), TemporaryDirectory() as tmp:
                project = Path(tmp).resolve()
                for options in ({}, dict(progress=True), dict(trail=True)):
                    self.assertNotIn(RESUME_START, enable(project, host, preview=True, **options))
                preview = enable(project, host, resume=True, preview=True)
                self.assertEqual(call("enable", project, "--host", host, "--resume", "--preview"),
                                 (0, preview + "\n", ""))
                self.assertEqual(preview.count(RESUME_START), 1)
                for marker in (GOALS_START, PROGRESS_START, "--memory", "thought keep"):
                    self.assertNotIn(marker, preview)
                for phrase in ("Choose at most one", "curiosity_resume", "curious-loop resume",
                               "complete history", "dismiss",
                               "(action, at, target)", "final turn", "store no history", "Never seek more data"):
                    self.assertIn(phrase, preview)
                self.assertEqual(list(project.iterdir()), [])
                enable(project, host, resume=True)
                target = project / name
                original = target.read_bytes()
                self.assertEqual(installed(original.decode()), {"basic", "resume"})
                self.assertIn("Already enabled", enable(project, host, resume=True))
                self.assertEqual(target.read_bytes(), original)
                self.assertEqual(list(project.iterdir()), [target])

    def test_append_once_to_progress_with_verified_backup(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            project = root / "project"
            project.mkdir()
            enable(project, progress=True)
            target = project / "AGENTS.md"
            original = target.read_bytes()
            extra = block("resume.md", RESUME_START, RESUME_END)
            self.assertTrue(enable(project, resume=True, preview=True).endswith(extra))
            with self.assertRaisesRegex(ValueError, "backup-dir"):
                enable(project, resume=True)
            self.assertEqual(target.read_bytes(), original)
            enable(project, resume=True, backup_dir=root)
            saved, = root.glob("AGENTS.md.*.bak")
            self.assertEqual(saved.read_bytes(), original)
            self.assertEqual(target.read_bytes(), original + b"\n\n" + extra.encode())
            self.assertEqual(installed(target.read_text(encoding="utf8")), {"basic", "goals", "progress", "resume"})
            self.assertIn("Already enabled", enable(project, progress=True, resume=True))

    def test_reject_edited_partial_duplicate_and_orphan_blocks(self):
        extra = block("resume.md", RESUME_START, RESUME_END)
        for text in (block() + extra.replace("curiosity_resume", "edited"),
                     block() + RESUME_START, block() + RESUME_END, block() + extra * 2, extra):
            with self.assertRaisesRegex(ValueError, "Review it manually"):
                installed(text)

    @skipUnless(shutil.which("node"), "Node is optional for adapter parity checks")
    def test_node_replays_only_final_turn_and_preserves_pending_and_dismissed(self):
        from curious.resume import resume, simulated

        script = """
import assert from 'node:assert/strict'
import childProcess from 'node:child_process'
import { readFileSync } from 'node:fs'
import { syncBuiltinESMExports } from 'node:module'
const { executable, requests } = JSON.parse(readFileSync(0, 'utf8'))
const { spawnSync } = childProcess
childProcess.spawnSync = (file, args, options) => {
  assert.equal(file, executable)
  assert.deepEqual(args, ['resume'])
  assert.equal(options.shell, false)
  return spawnSync(file, ['-B', '-X', 'utf8', '-m', 'curious', ...args], options)
}
syncBuiltinESMExports()
const { curiosityResume } = await import('./examples/drive.mjs')
assert.throws(() => curiosityResume({turns: []}, 'relative'), TypeError)
const large = {id: 'id', facts: {['雨'.repeat(64)]: true}}
const batch = {events: Array(512).fill(large)}
assert.throws(() => curiosityResume({turns: Array(24).fill(batch)}, executable), RangeError)
for (const invalid of [
  {turns: [], memory: undefined}, {turns: '[]'}, {turns: [{events: [], dismiss: undefined}]},
  {turns: [{events: [{id: 'id', facts: {rain: 0}}]}]}, {turns: [{dismiss: false}]},
  {turns: [{events: [{id: 'id', facts: {rain: true}, extra: undefined}]}]},
  {turns: [{events: [], dismiss: 'rain'}]}, {turns: [{dismiss: 'rain', reason: ''}]},
]) assert.throws(() => curiosityResume(invalid, executable), TypeError)
console.log(JSON.stringify(requests.map(req => curiosityResume(req, executable))))
"""
        turns = simulated("reverse")
        dismissed = simulated("dismiss")
        histories = [turns[:3], turns[:3] + [turns[2]], dismissed[:4], dismissed, turns[:6], turns,
                     [dict(events=[event for turn in turns for event in turn["events"]])]]
        requests = [dict(turns=history) for history in histories]
        payload = json.dumps(dict(executable=sys.executable, requests=requests))
        output = subprocess.check_output(["node", "--input-type=module", "-e", script],
                                         input=payload, encoding="utf8", timeout=30)
        result = json.loads(output)
        self.assertEqual(result, [resume(history) for history in histories])
        self.assertEqual(result[0]["pending"], result[1]["pending"])
        self.assertEqual(result[1]["updates"], [])
        self.assertEqual(result[2]["dismissed"], ["on_time"])
        self.assertIsNone(result[2]["pending"])
        self.assertEqual([u["action"] for u in result[-1]["updates"]], ["ask", "review", "ask", "review"])
