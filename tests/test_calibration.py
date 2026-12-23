"""The past may change a prompt or forecast, never the actual observations."""

from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from curious import calibration, trail_store
from curious.enable import CALIBRATE_END, CALIBRATE_START, block, enable, installed
from curious.trail import request, trail
from examples.calibration import run
from test_cli import call
from test_trail import event
from tools.build_trail import build


class Calibration(TestCase):
    def setUp(self):
        self.past, self.first, self.solo = calibration.example(22)
        self.other = dict(records=[event("other", False, True, False)])
        self.turns = [self.past, self.first, self.solo, self.other]

    def test_never_train_the_question_on_the_calibration_rows(self):
        original = deepcopy(self.turns)
        past = trail([self.past])
        self.assertEqual((past["at"], past["action"], past["map"], past["records"]), (1, "quiet", [], 0))
        self.assertEqual(past["calibration_records"], 128)
        for end, action in enumerate(("ask", "follow", "review"), 2):
            current = trail(self.turns[:end])
            baseline = trail(self.turns[1:end])
            self.assertEqual(current["action"], action)
            for field in ("action", "target", "records", "conditions", "rules", "leader", "model"):
                self.assertEqual(current.get(field), baseline.get(field))
        self.assertIsNone(current["weight"])
        self.assertEqual(baseline["weight"], 0.9025)
        self.assertEqual(current["leader"], "cache")
        self.assertEqual(self.turns, original)

    def test_each_split_uses_its_own_pairs_only(self):
        self.past["calibration"][64:] = calibration.example(30)[0]["calibration"][64:]
        result = trail(self.turns)
        a, b = result["comparisons"]
        self.assertAlmostEqual(a["p_true"], 24 / 36)
        self.assertAlmostEqual(b["p_true"], 4 / 36)
        self.assertEqual([item["calibration"]["pairs"] for item in (a, b)], [32, 32])
        self.assertEqual(trail(self.turns[:3])["comparisons"][1]["p_true"], 0.5)
        self.assertEqual(trail(self.turns[:2] + [self.other, self.solo]), result)

    def test_ties_and_repeated_ids_do_not_create_extra_certainty(self):
        repeated = trail(self.turns[:3] + [self.solo])
        self.assertEqual(repeated["action"], "quiet")
        item, = repeated["map"]
        self.assertEqual(item["comparisons"][0]["true"], 1)
        opposite = dict(records=[event("slow", True, False, False)])
        review = trail(self.turns[:3] + [opposite, self.other])
        self.assertIsNone(review["leader"])
        self.assertEqual(review["comparisons"][0]["p_true"], 0.5)
        self.assertEqual(trail(self.turns + [opposite])["map"], trail(self.turns)["map"])

    def test_asymmetric_evidence_never_uses_the_other_setting_as_a_substitute(self):
        self.past["calibration"] = self.past["calibration"][:64]
        for end in (2, 3, 4):
            result = trail(self.turns[:end])
            self.assertEqual(result["action"], "quiet")
            item, = result["map"]
            self.assertFalse(item["supported"])
            self.assertNotIn("question", item)
            self.assertNotIn("leader", item)
            a, b = item["comparisons"]
            self.assertEqual(b["calibration"]["reason"], "too_few_pairs")
            self.assertIsNone(b["calibration"]["lower"])
            self.assertEqual(b["p_true"], 0.5)
        self.assertAlmostEqual(a["p_true"], 2 / 3)

    def test_support_thresholds_reject_tiny_or_one_sided_samples(self):
        pairs = self.past["calibration"]
        for count, supported in ((7, False), (8, True)):
            past = dict(calibration=pairs[:2 * count] + pairs[64:64 + 2 * count])
            result = trail([past, self.first])
            self.assertEqual(result["map"][0]["supported"], supported)
        for row in pairs:
            row["results"]["fast"] = False
        result = trail(self.turns)
        self.assertEqual(result["action"], "quiet")
        for case in result["map"][0]["comparisons"]:
            self.assertEqual(case["calibration"]["matches"], 32)
            self.assertEqual(case["calibration"]["reason"], "imbalanced_starts")
            self.assertEqual(case["p_true"], 0.5)

    def test_missing_cohort_is_backwards_compatible_and_dismissal_sticks(self):
        plain = trail(self.turns[1:])
        self.assertNotIn("calibration_records", plain)
        self.assertNotIn("p_true", plain["comparisons"][0])
        quiet = trail(self.turns[:2] + [dict(dismiss="fast")] + self.turns[2:])
        self.assertEqual((quiet["action"], quiet["map"], quiet["dismissed"]), ("quiet", [], ["fast"]))

    def test_invalid_cohorts_and_total_bounds(self):
        data = self.past["calibration"]
        for history in ([self.first, self.past], [self.past, self.past],
                        [dict(calibration=[])], [dict(calibration=data[:-1])],
                        [dict(calibration=[data[1], data[64]])],
                        [dict(calibration=[data[0]] * 2)], [self.past, dict(dismiss="fast")],
                        [self.past, dict(records=data[:1])], [self.past, dict(records=[
                            event("fresh", True, True, True) | dict(results=dict(other=True))])],
                        [self.past] + [self.first] * 25,
                        [self.past] + [dict(records=[])] * 64):
            with self.subTest(n=len(history)), self.assertRaises(ValueError):
                trail(history)
        self.assertEqual(trail([self.past] + [self.first] * 24)["records"], 16)

    def test_cli_and_embedded_slider_have_identical_predictions(self):
        code, out, err = call("trail", "--calibration-demo")
        self.assertEqual((code, err), (0, ""))
        samples = json.loads(out)["feedback"]
        self.assertEqual(len(samples), 33)
        for i, sample in enumerate(samples):
            self.assertEqual(sample["matches"], i)
            self.assertEqual(sample["baseline"], 0.905)
            self.assertEqual(sample["action"], "follow" if i >= 21 else "quiet")
            self.assertAlmostEqual(sample["p_true"], (i + 2) / 36 if i >= 21 else 0.5)
        self.assertIn("const feedback = " + json.dumps(samples), build())
        self.assertEqual(request(StringIO(json.dumps(dict(turns=self.turns)))), trail(self.turns))

    def test_the_reliable_target_is_selected_over_the_alphabetical_tie_break(self):
        example = run()
        self.assertEqual((example["ordinary"], example["calibrated"]), ("cheap", "fast"))
        self.assertEqual(example["comparisons"]["cheap"][0]["p_true"], 0.5)

    def test_saved_cohort_replays_after_restart_and_cannot_be_replaced(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            project, private = root / "project", root / "private"
            project.mkdir()
            private.mkdir(mode=0o700)

            def send(turn):
                return trail_store.run(private, StringIO(json.dumps(turn)))

            with patch("pathlib.Path.cwd", return_value=project):
                for i, turn in enumerate(self.turns, 1):
                    self.assertEqual(send(turn), trail(self.turns[:i]))
                    replay = send(turn)
                    self.assertEqual((replay["action"], replay["at"]), ("quiet", i))
                    self.assertEqual(replay["calibration_records"], 128)
                with self.assertRaises(ValueError):
                    send(calibration.example(23)[0])
                with self.assertRaises(ValueError):
                    send(dict(records=self.past["calibration"][:1]))
                self.assertEqual(trail_store.run(private, None), trail(self.turns) | dict(snapshot=True))
                self.assertEqual(len(list(private.glob("*/*.json"))), 4)

    def test_project_opt_in_preserves_previous_installations(self):
        extra = block("calibrate.md", CALIBRATE_START, CALIBRATE_END)
        with self.assertRaises(ValueError):
            installed(block() + extra)
        for host, filename in (("codex", "AGENTS.md"), ("claude", "CLAUDE.md"), ("gemini", "GEMINI.md")):
            with self.subTest(host=host), TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                project = root / "project"
                project.mkdir()
                self.assertIn(extra, call("enable", project, "--host", host, "--calibrate", "--preview")[1])
                self.assertFalse(list(project.iterdir()))
                enable(project, host, trail=True)
                original = (project / filename).read_bytes()
                self.assertNotIn(CALIBRATE_START, original.decode())
                enable(project, host, calibrate=True, backup_dir=root)
                saved, = root.glob("*.bak")
                self.assertEqual(saved.read_bytes(), original)
                new = (project / filename).read_bytes()
                self.assertEqual(new, original + b"\n\n" + extra.encode())
                self.assertEqual(installed(new.decode()), {"basic", "trail", "calibrate"})
                self.assertIn("Already enabled", enable(project, host, calibrate=True))
