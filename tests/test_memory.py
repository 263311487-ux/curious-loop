import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from curious import engine, docs_probe, experiment, wander
from test_cli import call


class TestMemory(TestCase):
    def test_moved_evidence(self):
        for name, fn in [("notes", lambda s: docs_probe.discover(s, "README.md", "{}")),
                         ("garden", lambda s: wander.discover(s, "garden.md"))]:
            data = Path(f"examples/{name}.md").read_text(encoding="utf8")
            self.assertEqual(engine.identify(fn(data)[0]), engine.identify(fn("\n" + data)[0]))

    def test_raw_counts_change_the_receipt(self):
        data = Path("examples/results.csv").read_text(encoding="utf8")
        one = experiment.discover(data, "a.csv")[0]
        two = experiment.discover(data.replace("81,90", "162,180").replace("2,10", "4,20"), "a.csv")[0]
        self.assertNotEqual(engine.identify(one), engine.identify(two))
        self.assertEqual(two["counts"]["Atlas"]["Hard"]["trials"], 20)

    def test_watch_rechecks_and_suppresses_repeats(self):
        with TemporaryDirectory() as d, patch("curious.__main__.time.sleep") as wait:
            path = Path(d) / "notes.md"
            path.write_text("- [ ] What changed?", encoding="utf8")
            code, out, _ = call("run", "--memory", d, "--checks", 3, "--json",
                                "--notes", path, "--interval", 5)
            self.assertEqual(code, 0)
            self.assertEqual(wait.call_count, 2)
            self.assertEqual(len(json.loads(out)), 1)
        self.assertEqual(call("run", "--checks", 2, "--notes", "examples/notes.md")[0], 2)
