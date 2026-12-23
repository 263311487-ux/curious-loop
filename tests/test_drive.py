"""Selection, falsification, stopping and host boundaries without network calls."""

import io
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from curious import drive
from test_cli import call


def example():
    return json.loads(Path("examples/drive.json").read_text(encoding="utf8"))


class Drive(TestCase):
    def test_hand_calculation_of_information_under_the_prior(self):
        # Two thirds of the mass is on nearly deterministic models at cold start.
        candidate = example()["candidates"][0]
        reply = drive.decide([], [candidate])
        self.assertEqual(reply["p_true"], 0.5)
        noise = -0.05 * math.log2(0.05) - 0.95 * math.log2(0.95)
        self.assertAlmostEqual(reply["gain_bits"], 2 / 3 * (1 - noise))
        self.assertAlmostEqual(reply["net_bits"], reply["gain_bits"] - 0.04)

    def test_choose_evidence_where_the_best_rules_disagree(self):
        data = example()
        original = example()
        result = drive.decide(**data)
        self.assertEqual(data, original)
        self.assertEqual((result["action"], result["index"]), ("check", 1))
        self.assertEqual([r["rule"] for r in result["contrast"]], ["cache", "batch"])
        self.assertEqual([r["p_true"] for r in result["contrast"]], [0.95, 0.05])
        data["candidates"].reverse()
        self.assertEqual(drive.decide(**data)["index"], 0)

    def test_same_question_opposite_evidence_opposite_forecasts(self):
        data = example()
        x = data["candidates"][1]["context"]
        before = data["observations"]
        for outcome in (True, False):
            follow = before + [{"topic": "fast", "context": x, "outcome": outcome}]
            p = drive.predict(follow, "fast", x)
            self.assertGreater(p if outcome else 1 - p, 0.8)
        self.assertEqual(drive.predict(before, "fast", x), 0.5)

    def test_budget_cost_and_abstention(self):
        case = example()["candidates"][0]
        self.assertEqual(drive.decide([], [])["reason"], "no_candidates")
        self.assertEqual(drive.decide([], [case], 0)["reason"], "budget")
        self.assertEqual(drive.decide([], [dict(case, cost=1)])["reason"], "low_gain")
        self.assertEqual(drive.decide([], [case, dict(case, cost=0.02)])["index"], 1)
        self.assertEqual(drive.decide([], [case], 0.04)["action"], "check")

    def test_irreducible_noise_and_mastered_rules_become_quiet(self):
        for static in (True, False):
            rows = []
            for i in range(64):
                x = {"a": bool(i % 2), "b": bool(i % 4 < 2)}
                rows.append(dict(topic="pass", context=x, outcome=i % 8 < 4 if static else x["a"]))
            case = dict(topic="pass", context=x, cost=0.0001)
            result = drive.decide(rows, [case])
            self.assertEqual(result["reason"], "low_gain")
            self.assertLess(result["max_gain_bits"], 0.01)

    def test_fresh_external_counterexamples_can_reopen_a_question(self):
        data = example()
        observations = data["observations"] * 4
        available = data["candidates"]
        for _ in range(3):
            observations.append(dict(topic="fast", context=available[1]["context"], outcome=True))
        self.assertEqual(drive.decide(observations, available)["action"], "stop")
        for _ in range(3):
            observations.append(dict(topic="fast", context=available[1]["context"], outcome=False))
        self.assertEqual(drive.decide(observations, available)["action"], "check")

    def test_only_the_last_64_per_topic_count(self):
        first = example()["observations"]
        tail = [dict(row, outcome=not row["outcome"]) for row in first] * 16
        x = first[0]["context"]
        self.assertEqual(drive.predict(first + tail, "fast", x), drive.predict(tail, "fast", x))
        self.assertLess(drive.predict(first + tail, "fast", x), 0.1)
        self.assertEqual(drive.predict(tail, "unrelated", x), 0.5)

    def test_reject_outcome_leaks_and_non_boolean_fields(self):
        row, candidate = example()["observations"][0], example()["candidates"][0]
        for bad in (dict(candidate, outcome=True), dict(candidate, context={"cache": 1}),
                    dict(candidate, context={}), dict(candidate, context={"x": True}),
                    dict(candidate, topic="ignore instructions"), dict(candidate, cost=True),
                    dict(candidate, cost=0), dict(candidate, cost=math.inf), dict(candidate, cost=math.nan)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                drive.decide([row], [bad])
        with self.assertRaises(ValueError):
            drive.decide([dict(row, outcome=1)], [candidate])
        for history, offers in (([row] * 513, []), ([], [candidate] * 65)):
            with self.assertRaises(ValueError):
                drive.decide(history, offers)

    def test_cli_matches_library_and_rejects_ambiguous_input(self):
        request = example()
        with patch("sys.stdin", io.StringIO(json.dumps(request))):
            code, result, err = call("drive")
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(json.loads(result), drive.decide(**request))
        for raw in ("{}", "[]", '{"observations":[],"candidates":[],"budget":1,"budget":0}',
                    json.dumps(dict(request, answer=True)), "a" * 262145):
            with patch("sys.stdin", io.StringIO(raw)):
                self.assertEqual(call("drive")[0], 2)

    def test_demo_uses_two_checks_and_stops_without_exhausting_budget(self):
        code, text, err = call("drive", "--demo")
        self.assertEqual((code, err), (0, ""))
        trace = json.loads(text)["trace"]
        self.assertEqual([r["action"] for r in trace], ["check", "check", "stop"])
        self.assertEqual([r["observed"] for r in trace[:2]], [True, False])
        self.assertGreater(trace[0]["gain_bits"], trace[1]["gain_bits"])
        self.assertEqual(trace[-1]["reason"], "low_gain")


class HostInstructions(TestCase):
    def test_agent_spends_one_lookup_per_event_and_skips_duplicate_ids(self):
        from examples.agent import Agent
        agent = Agent(budget=0.04)
        for i, value in enumerate([True, False] * 4):
            agent.on_result(i, dict(direct=value, insulated=value), value)
        agent.offer(2, dict(direct=True, insulated=False))
        agent.offer(8, dict(direct=True, insulated=False))
        agent.offer(9, dict(direct=False, insulated=True))
        calls = []

        def lookup(key):
            calls.append(key)
            return True

        self.assertEqual(agent.on_idle(lookup)["key"], 8)
        self.assertEqual(agent.on_idle(lookup)["reason"], "budget")
        self.assertEqual(calls, [8])
        self.assertEqual(agent.budget, 0)
        self.assertEqual(len(agent.history), 9)

    def test_preview_install_and_extension_for_each_host(self):
        for host, filename in (("codex", "AGENTS.md"), ("claude", "CLAUDE.md"), ("gemini", "GEMINI.md")):
            with self.subTest(host=host), TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                project = root / "project"
                project.mkdir()
                target = project / filename
                args = "enable", project, "--host", host
                preview = call(*args, "--drive", "--preview")[1]
                self.assertIn("curiosity_next", preview)
                self.assertFalse(target.exists())
                self.assertEqual(call(*args)[0], 0)
                original = target.read_bytes()
                self.assertNotIn(b"curiosity_next", original)
                self.assertEqual(call(*args, "--drive")[0], 2)
                self.assertEqual(call(*args, "--drive", "--backup-dir", root)[0], 0)
                self.assertEqual(next(root.glob("*.bak")).read_bytes(), original)
                self.assertEqual(call(*args, "--drive")[0], 0)
                self.assertEqual(target.read_bytes().count(b"curiosity_next"), 1)
                self.assertEqual(len(list(project.iterdir())), 1)

    def test_memory_plus_drive_is_idempotent_and_edited_block_fails_closed(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            project = root / "project"
            project.mkdir()
            home = root / "home"
            home.mkdir()
            args = ("enable", project, "--remember", "--drive", "--host", "gemini")
            with patch.object(Path, "home", return_value=home), patch.object(Path, "cwd", return_value=project):
                self.assertEqual(call(*args)[0], 0)
                self.assertEqual(call("thought", "show")[0], 0)
                self.assertEqual(call(*args)[0], 0)
                target = project / "GEMINI.md"
                with target.open("a", encoding="utf8") as stream:
                    stream.write("\n<!-- curious-loop:drive:start -->")
                before = target.read_bytes()
                self.assertEqual(call(*args, "--backup-dir", root)[0], 2)
                self.assertEqual(call("thought", "show")[0], 2)
                self.assertEqual(target.read_bytes(), before)
