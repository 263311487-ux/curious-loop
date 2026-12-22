"""Exercise the paired command and reconstruct the public demo entirely offline."""

from contextlib import redirect_stderr, redirect_stdout
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import mock_open, patch

from test_cli import call
from tools import verify_paired


SAMPLE = verify_paired.CSV.read_text(encoding="utf8")


class PairedCLI(TestCase):
    def test_public_totals_and_unchanged_pytest_score(self):
        code, out, err = call("paired", "--demo", "--json")
        self.assertEqual((code, err), (0, ""))
        row, = json.loads(out)
        self.assertEqual((row["kind"], row["status"]), ("paired", "counterexample"))
        report = row["comparison"]
        keys = "total before after both neither gained lost net".split()
        self.assertEqual([report[k] for k in keys], [500, 345, 359, 325, 121, 34, 20, 14])
        self.assertEqual((len(report["groups"]), len(report["changes"])), (12, 54))
        group = "pytest-dev__pytest"
        entry, = [g for g in report["groups"] if g["group"] == group]
        self.assertEqual([entry[k] for k in keys], [19, 14, 14, 13, 4, 1, 1, 0])
        flips = {r["task"]: (r["before"], r["after"]) for r in report["changes"] if r["group"] == group}
        self.assertEqual(flips, {group + "-6197": (1, 0), group + "-5787": (0, 1)})
        code, text, err = call("paired", "--demo")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("14/19", text)
        for task in flips:
            self.assertIn(task, row["next"])
            self.assertIn(task, text)

    def test_csv_bytes_allow_one_bom_and_reject_two(self):
        for n in (0, 1, 2):
            data = ("\ufeff" * n + "task,group,before,after\r\nx,a,1,0\r\n").encode()
            with self.subTest(n=n), patch.object(Path, "is_file", return_value=True), \
                    patch.object(Path, "is_symlink", return_value=False), \
                    patch.object(Path, "open", mock_open(read_data=data)):
                code, out, err = call("paired", "--csv", "input.csv", "--json")
                if n == 2:
                    self.assertEqual((code, out), (2, ""))
                    self.assertTrue(err)
                else:
                    self.assertEqual((code, err), (0, ""))
                    row, = json.loads(out)
                    self.assertEqual((row["source"], row["comparison"]["lost"]), ("input.csv", 1))

    def test_invalid_modes_never_export(self):
        with patch("curious.lab_export.export") as export:
            for flags in [(), ("--csv", "a.csv", "--demo"), ("--demo", "--html", "a.html")]:
                with self.subTest(flags=flags), self.assertRaises(SystemExit) as exc:
                    call("paired", *flags)
                self.assertEqual(exc.exception.code, 2)
            self.assertEqual(call("paired", "--html", "a.html", "--json")[0], 2)
            export.assert_not_called()

    def test_offline_export_embeds_all_source_rows(self):
        saved = mock_open()
        original = Path.open

        def capture(path, *args, **kwargs):
            if path == Path("offline.html"):
                return saved(*args, **kwargs)
            return original(path, *args, **kwargs)

        with patch.object(Path, "open", capture):
            code, _, err = call("paired", "--html", "offline.html")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(saved.call_args.args[0], "x")
        html = saved().write.call_args.args[0]
        self.assertIn(SAMPLE, html)
        self.assertNotIn("{{SAMPLE_CSV}}", html)
        self.assertNotRegex(html, r"(?i)<script\b[^>]*\bsrc\s*=")
        self.assertIn("script-src 'sha256-", html)


class VerifyPaired(TestCase):
    def setUp(self):
        rows = list(csv.DictReader(StringIO(SAMPLE)))
        self.a, self.b = [{r["task"]: {"resolved": r[key] == "1"} for r in rows}
                          for key in ("before", "after")]

    def test_local_verification_matches_by_id_and_checks_byte_order(self):
        raw = [json.dumps(self.a).encode(), json.dumps(dict(reversed(self.b.items()))).encode()]
        digests = tuple(sha256(s).hexdigest() for s in raw)
        output = StringIO()
        with patch("sys.argv", ["verify_paired", "--files", "a.json", "b.json"]), \
                patch.object(verify_paired, "download", side_effect=AssertionError("Unexpected download")), \
                patch.object(verify_paired, "DIGESTS", digests), \
                patch.object(Path, "read_bytes", side_effect=raw + raw[::-1]), redirect_stdout(output):
            verify_paired.main()
            self.assertIn("500 matched tasks", output.getvalue())
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as exc:
                verify_paired.main()
            self.assertEqual(exc.exception.code, 2)

    def test_reject_incomplete_mismatched_duplicate_or_non_boolean_sources(self):
        first = json.dumps(self.a)
        task = next(iter(self.a))
        self.b["extra__task-42"] = self.b.pop(task)
        duplicate = '{"' + task + '":{"resolved":false},' + first[1:]
        for left, right in [("{}", "{}"), (first, json.dumps(self.b)), (duplicate, first),
                            (first, json.dumps({**self.a, task: {"resolved": 1}}))]:
            with self.assertRaises(ValueError):
                verify_paired.rebuild(left, right)
