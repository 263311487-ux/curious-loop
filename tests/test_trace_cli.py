"""Exercise trace against local Git objects, without a checkout or a remote."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
GUIDE = "PRIVATE_NOTE\nTry \x60npm run check\x60.\n"
BEFORE = '{"version":"5.2.4","scripts":{"check":"echo PRIVATE_OLD","test":"ok"}}'
AFTER = '{"version":"5.2.4","scripts":{"test":"ok","lint":"echo PRIVATE_NEW","PRIVATE name":"ok"}}'


def supports_local_trace():
    return shutil.which("git") and subprocess.run(
        ["git", "--no-lazy-fetch", "--version"], capture_output=True, timeout=10,
    ).returncode == 0


@unittest.skipUnless(supports_local_trace(), "Tracing a repository needs Git with --no-lazy-fetch")
class TraceCLI(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name) / "local history.git"
        self.repo.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        self.env.update(
            GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=str(self.repo / "no-global-config"),
            GIT_ALLOW_PROTOCOL="", GIT_CEILING_DIRECTORIES=temp.name,
            GIT_AUTHOR_NAME="Example", GIT_COMMITTER_NAME="Example",
            GIT_AUTHOR_EMAIL="test@example.org", GIT_COMMITTER_EMAIL="test@example.org",
        )
        self.git("init", "--quiet", "--bare", "--template=", ".")

    def git(self, *args, data=""):
        result = subprocess.run(
            ["git", "-c", "core.hooksPath=no-hooks", *args], cwd=self.repo, env=self.env,
            input=data.encode(), capture_output=True, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.decode("ascii").strip()

    def commit(self, *parents, guide=GUIDE, manifest=AFTER):
        entries = []
        for name, content in (("README.md", guide), ("package.json", manifest)):
            if content is not None:
                blob = self.git("hash-object", "-w", "--stdin", data=content)
                entries.append(f"100644 blob {blob}\t{name}\n")
        tree = self.git("mktree", data="".join(entries))
        flags = [arg for parent in parents for arg in ("-p", parent)]
        return self.git("commit-tree", tree, *flags, "-m", "PRIVATE_MESSAGE")

    def trace(self, *args, code=0):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", "-m", "curious", "trace", str(self.repo), *args],
            cwd=ROOT, env=self.env, capture_output=True, encoding="utf-8", timeout=30,
        )
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertNotIn("PRIVATE", result.stdout + result.stderr)
        return result.stdout

    def report(self, status, reason, *args):
        row = json.loads(self.trace("--json", *args))
        self.assertEqual((row["status"], row["reason"]), (status, reason))
        if status != "traced":
            self.assertIsNone(row["parent"])
            self.assertIsNone(row["child"])
        return row

    def test_moved_line_and_latest_recurrence(self):
        old = self.commit(manifest=BEFORE)
        broken = self.commit(old)
        fixed = self.commit(broken, manifest=BEFORE)
        changed = self.commit(fixed)
        later = self.commit(changed, guide="\n\n" + GUIDE + GUIDE,
                            manifest='{"version":"5.3.3","scripts":{"lint":"ok"}}')
        self.git("update-ref", "HEAD", later)

        row = self.report("traced", "definition-removed", "--depth", "2")
        self.assertEqual((row["script"], row["steps"]), ("check", 2))
        for key, commit, line, declared, version in [
            ("start", later, 4, False, "5.3.3"),
            ("parent", fixed, 2, True, "5.2.4"),
            ("child", changed, 2, False, "5.2.4"),
        ]:
            snapshot = row[key]
            self.assertEqual((snapshot["commit"], snapshot["line"]), (commit, line))
            self.assertIs(snapshot["declared"], declared)
            self.assertEqual(snapshot["version"], version)
        self.assertIs(row["readme_unchanged"], True)
        self.assertEqual(row["added_scripts"], ["lint"])
        self.assertIn("check", self.trace())

        pinned = self.report("traced", "definition-removed", "--rev", broken, "--depth", "1")
        self.assertEqual((pinned["parent"]["commit"], pinned["child"]["commit"]), (old, broken))
        self.assertEqual(pinned["steps"], 1)

    def test_merge_compares_the_first_parent_even_if_the_second_matches_the_tree(self):
        root = self.commit(manifest=BEFORE)
        main = self.commit(root, manifest=BEFORE)
        side = self.commit(root)
        merge = self.commit(main, side)
        self.git("update-ref", "HEAD", merge)
        row = self.report("traced", "definition-removed", "--depth", "1")
        self.assertEqual((row["parent"]["commit"], row["child"]["commit"]), (main, merge))

    def test_new_example_with_and_without_a_removed_definition(self):
        old = self.commit(guide="Setup", manifest="{}")
        guide = GUIDE + "\x60npm run publish:docs\x60\n"
        added = self.commit(old, guide=guide, manifest="{}")
        unrelated = self.commit(added, guide="Setup", manifest=BEFORE)
        both = self.commit(unrelated)
        self.git("update-ref", "HEAD", both)
        row = self.report("traced", "example-appeared", "--rev", added, "--script", "publish:docs")
        self.assertEqual((row["script"], row["child"]["line"]), ("publish:docs", 3))
        self.assertIsNone(row["parent"]["line"])
        self.assertIsNone(row["parent"]["version"])
        self.assertIs(row["parent"]["declared"], False)
        self.assertIs(row["readme_unchanged"], False)
        row = self.report("traced", "both-changed")
        self.assertIsNone(row["parent"]["line"])
        self.assertIs(row["parent"]["declared"], True)

    def test_depth_counts_parent_edges_including_identical_trees(self):
        root = self.commit(manifest=BEFORE)
        first = self.commit(root)
        tip = self.commit(first)
        self.git("update-ref", "HEAD", tip)
        limited = self.report("inconclusive", "depth-limit", "--depth", "1")
        self.assertEqual(limited["steps"], 1)
        found = self.report("traced", "definition-removed", "--depth", "200")
        self.assertEqual((found["steps"], found["child"]["commit"]), (2, first))

    def test_only_the_markdown_fence_changed(self):
        root = self.commit(guide="~~~\nnpm run check\n~~~")
        tip = self.commit(root, guide="~~~sh\nnpm run check\n~~~")
        self.git("update-ref", "HEAD", tip)
        self.report("traced", "example-appeared")
        self.assertIn("no recognized example", self.trace())

    def test_missing_at_root_and_gaps_cannot_establish_a_transition(self):
        root = self.commit()
        fixed = self.commit(root, manifest=BEFORE)
        gap = self.commit(fixed, manifest=None)
        tip = self.commit(gap)
        self.git("update-ref", "HEAD", tip)
        self.assertEqual(self.report("inconclusive", "history-gap")["steps"], 0)
        self.trace("--rev", gap, code=2)
        row = self.report("inconclusive", "history-end", "--rev", root)
        self.assertEqual(row["steps"], 0)

    def test_malformed_manifest_stops_the_search(self):
        root = self.commit(manifest=BEFORE)
        bad = self.commit(root, manifest='{"scripts": "PRIVATE_INVALID"}')
        tip = self.commit(bad)
        self.git("update-ref", "HEAD", tip)
        self.report("inconclusive", "history-gap")
        self.trace("--rev", bad, code=2)

    def test_quiet_states_do_not_search_older_mismatches(self):
        old = self.commit()
        fixed = self.commit(old, manifest=BEFORE)
        ignored = self.commit(fixed, guide="\x60npm run check --workspace other\x60")
        self.git("update-ref", "HEAD", ignored)
        for reason, args in [
            ("no-examples", ()),
            ("all-declared", ("--rev", fixed)),
            ("not-missing", ("--rev", old, "--script", "test")),
            ("not-missing", ("--rev", old, "--script", "Check")),
        ]:
            with self.subTest(reason=reason, args=args):
                row = self.report("quiet", reason, *args)
                self.assertEqual(row["steps"], 0)

    def test_invalid_arguments(self):
        root = self.commit()
        tip = self.commit(root)
        self.git("update-ref", "HEAD", tip)
        for args in [("--depth", "0"), ("--depth", "201"), ("--rev", tip[:10]),
                     ("--rev", "HEAD^"), ("--script", "two words")]:
            with self.subTest(args=args):
                self.trace(*args, code=2)

    def test_rejects_non_repository_and_subdirectory_with_their_own_files(self):
        self.repo = self.repo.parent / "project"
        self.repo.mkdir()
        docs = self.repo / "docs"
        docs.mkdir()
        files = {docs / "README.md": GUIDE.encode(), docs / "package.json": BEFORE.encode()}
        for path, content in files.items():
            with path.open("xb") as stream:
                stream.write(content)
        self.trace(code=2)
        self.git("init", "--quiet", "--template=", ".")
        self.git("update-ref", "HEAD", self.commit())
        self.repo = docs
        self.trace(code=2)
        for path, content in files.items():
            self.assertEqual(path.read_bytes(), content)

    def test_shallow_boundary_hides_a_transition_even_when_objects_are_present(self):
        root = self.commit(manifest=BEFORE)
        boundary = self.commit(root)
        tip = self.commit(boundary)
        self.git("update-ref", "HEAD", tip)
        with (self.repo / "shallow").open("xb") as stream:
            stream.write((boundary + "\n").encode("ascii"))
        self.assertEqual(self.git("rev-parse", "--is-shallow-repository"), "true")
        self.report("inconclusive", "history-gap")

    def test_regular_repository_uses_head_and_leaves_working_files_alone(self):
        self.repo = self.repo.parent / "working tree"
        self.repo.mkdir()
        self.git("init", "--quiet", "--template=", ".")
        root = self.commit(manifest=BEFORE)
        tip = self.commit(root)
        self.git("update-ref", "HEAD", tip)
        files = {"README.md": b"Different guide", "package.json": BEFORE.encode()}
        for name, content in files.items():
            with (self.repo / name).open("xb") as stream:
                stream.write(content)
        row = self.report("traced", "definition-removed")
        self.assertEqual((row["start"]["commit"], row["start"]["line"]), (tip, 2))
        for name, content in files.items():
            self.assertEqual((self.repo / name).read_bytes(), content)

    def test_oversized_guide_breaks_the_evidence_chain(self):
        oversized = self.commit(guide=GUIDE.ljust(1_048_577), manifest=BEFORE)
        self.git("update-ref", "HEAD", self.commit(oversized))
        self.trace("--rev", oversized, code=2)
        self.report("inconclusive", "history-gap")

    def test_symbolic_link_blob_is_not_a_regular_guide(self):
        target = self.git("hash-object", "-w", "--stdin", data="other.md")
        package = self.git("hash-object", "-w", "--stdin", data=BEFORE)
        tree = self.git("mktree", data=f"120000 blob {target}\tREADME.md\n100644 blob {package}\tpackage.json\n")
        link = self.git("commit-tree", tree, "-m", "Link")
        self.git("update-ref", "HEAD", self.commit(link))
        self.trace("--rev", link, code=2)
        self.report("inconclusive", "history-gap")
