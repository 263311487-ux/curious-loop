import contextlib
import io
import json
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

from curious.__main__ import main


def call(*args):
    out, err = io.StringIO(), io.StringIO()
    with patch("sys.argv", ["curious-loop", *map(str, args)]):
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main()
    return code, out.getvalue(), err.getvalue()


class TestCLI(TestCase):
    def test_demo_is_reproducible(self):
        demo = call("demo", "--json")
        data = call("run", "--csv", "examples/results.csv", "--json")
        self.assertEqual(data[0], 0)
        self.assertEqual(json.loads(demo[1])[0]["steps"], json.loads(data[1])[0]["steps"])

    def test_rank_and_follow(self):
        with tempfile.TemporaryDirectory() as d:
            args = ("--memory", d, "--json")
            files = ("--notes", "examples/notes.md", "--manifest", "examples/package.json")
            code, out, _ = call("run", *args, *files)
            self.assertEqual(code, 0)
            row, = json.loads(out)
            self.assertEqual(row["kind"], "missing-script")
            review = ("record", row["id"], *args, "--result", "Renamed", "--evidence", "diff:1",
                      "--follow-up", "Are all callers updated?")
            self.assertEqual(call(*review)[0], 0)
            self.assertEqual(call(*review)[0], 2)
            child, lead = json.loads(call("run", *args, *files, "--limit", 2)[1])
            self.assertEqual(child["parent"], row["id"])
            self.assertEqual(child["prior_evidence"], "diff:1")
            self.assertEqual(lead["status"], "open")
            self.assertIn("cached", lead["question"])
            self.assertEqual(call("run", "--memory", d, *files, "--quiet"), (0, "", ""))
            self.assertEqual(json.loads(call("run", *args, *files)[1]), [])

    def test_bilingual_and_repeated(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "notes.md"
            f.write_text("尚未实测，值得查吗？\n尚未实测，值得查吗？\n- [x] TODO: already checked\n"
                         "~~~\nTODO: ignore this\n~~~\n", encoding="utf8")
            row, = json.loads(call("run", "--notes", f, "--json", "--limit", 10)[1])
            self.assertEqual(row["source"], "notes.md:1")
            self.assertEqual(row["question"], "尚未实测，值得查吗？")

    def test_invalid_args(self):
        for args in [("run",), ("run", "--manifest", "x"), ("run", "--limit", "0"),
                     ("run", "--csv", "nonexistent.csv"), ("run", "--wander", "--csv", "a"),
                     ("run", "--limit", "200", "--notes", "examples/notes.md")]:
            with self.subTest(args=args):
                self.assertEqual(call(*args)[0], 2)

    def test_review_requires_saved_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            for key in ["../../escape", "0" * 20]:
                self.assertEqual(call("record", key, "--memory", d, "--result", "x",
                                      "--evidence", "y")[0], 2)
            self.assertEqual(list(Path(d).iterdir()), [])
