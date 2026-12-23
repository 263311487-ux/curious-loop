"""Verify the choice independently by actually refitting both possible futures."""

from base64 import b64encode
from copy import deepcopy
from hashlib import sha256
from io import StringIO
import json
from random import Random
import re
from unittest import TestCase
from unittest.mock import Mock, patch

from curious.discover import discover, explore, predict, predict_many, request, simulated
from test_cli import call
from tools.build_discover import build


def refit_gain(records, target, index):
    hidden = [r["conditions"] for i, r in enumerate(records)
              if r["results"][target] is None and i != index]
    prior = predict_many(records, target, hidden)
    p = predict(records, target, records[index]["conditions"])
    gain = 0
    for answer, mass in ((True, p), (False, 1 - p)):
        branch = deepcopy(records)
        branch[index]["results"][target] = answer
        after = predict_many(branch, target, hidden)
        gain += mass * sum((a - b) ** 2 for a, b in zip(prior, after))
    return gain


class Discovery(TestCase):
    def test_actual_refits_match_fast_ranking_including_duplicate_settings(self):
        rng = Random(301)
        for n in (1, 2, 4, 8):
            records = []
            for i in range(20):
                x = {f"x{j}": rng.random() < 0.5 for j in range(n)}
                y = dict(signal=x["x0"], noise=rng.random() < 0.5) if i < 12 else dict(signal=None, noise=None)
                records.append(dict(id=f"r{i}", conditions=x, results=y))
            records[-1]["conditions"] = records[-2]["conditions"].copy()
            for row in discover(records)["profile"]:
                scores = {records[i]["id"]: refit_gain(records, row["target"], i) for i in range(12, 20)}
                self.assertAlmostEqual(row["gain"], max(scores.values()), places=10)
                self.assertAlmostEqual(row["gain"], scores[row["id"]], places=10)

    def test_the_checked_result_earns_no_credit(self):
        rows = simulated()[:25]
        self.assertEqual(discover(rows)["reason"], "no_peers")
        self.assertEqual(discover(rows[:24])["reason"], "no_peers")
        self.assertEqual(discover([])["reason"], "no_peers")
        rows = simulated()[17:]
        self.assertEqual(discover(rows)["reason"], "insufficient_evidence")
        noise = simulated()
        for row in noise:
            del row["results"]["fast"]
        self.assertEqual(discover(noise)["reason"], "low_gain")

    def test_no_target_and_equal_uncertainty_do_not_mean_equal_value(self):
        rows = simulated()
        decision = discover(rows)
        speed, retry = decision["profile"]
        self.assertEqual([speed["p_true"], retry["p_true"]], [0.5, 0.5])
        self.assertGreater(speed["gain"], 1)
        self.assertLess(retry["gain"], 0.01)
        self.assertEqual((decision["target"], decision["id"]), ("fast", "job_25"))
        for row in rows:
            row["conditions"] = dict(reversed(list(row["conditions"].items())))
            row["results"] = dict(a=row["results"]["retry"], z=row["results"]["fast"])
        self.assertEqual(discover(rows)["target"], "z")
        self.assertEqual(discover(rows)["gain"], decision["gain"])

    def test_population_changes_the_question_before_revealing_any_answer(self):
        rows = simulated()
        for r in rows[24:32]:
            r["conditions"] = dict(cache=False, batch=True)
        for r in rows[32:]:
            r["conditions"] = dict(cache=True, batch=False)
        self.assertFalse(rows[24]["conditions"]["cache"])
        self.assertEqual(discover(rows)["id"], "job_25")
        switched = rows[:24] + rows[32:] + rows[24:32]
        self.assertEqual(discover(switched)["id"], "job_25")
        self.assertEqual(discover(switched)["gain"], discover(simulated())["gain"])

    def test_earlier_answers_are_bound_to_previous_choices(self):
        rows = simulated()
        original = deepcopy(rows)
        first = dict(id="job_25", target="fast", value=False)
        second = dict(id="job_33", target="fast", value=True)
        for answer in (first, first | dict(value=True)):
            state = discover(rows, budget=2, answers=[answer])
            self.assertEqual((state["remaining"], state["id"]), (1, "job_33"))
            self.assertEqual(state["trace"][0]["p_true"], 0.5)
            self.assertEqual(state["p_true"] < 0.5, answer["value"])
            end = discover(rows, budget=2, answers=[answer, second])
            self.assertEqual((end["reason"], end["remaining"]), ("budget", 0))
            self.assertEqual(end["trace"][-1]["p_true"], state["p_true"])
        self.assertEqual(rows, original)
        for invalid in ([second], [first, first], [first | dict(target="retry")],
                        [first | dict(value=1)], [first | dict(extra=None)], None, {}):
            with self.assertRaises(ValueError):
                discover(rows, budget=2, answers=invalid)
        with self.assertRaises(ValueError):
            discover(rows, answers=[first, second])
        with self.assertRaises(ValueError):
            discover([], answers=[first])

    def test_callback_is_bounded_and_only_sees_the_selected_cells(self):
        rows = simulated()
        calls = []

        def verify(key, target):
            calls.append((key, target))
            rows.clear()  # Host mutation must not change later decisions.
            return len(calls) == 1

        out = explore(rows, verify, budget=2)
        self.assertEqual(calls, [("job_25", "fast"), ("job_33", "fast")])
        self.assertEqual(out["reason"], "budget")
        self.assertEqual([r["value"] for r in out["trace"]], [True, False])
        stop = Mock(return_value=None)
        self.assertEqual(explore(simulated(), stop, budget=0)["reason"], "budget")
        stop.assert_not_called()
        state = explore(simulated(), stop, budget=8)
        self.assertEqual((state["reason"], state["remaining"], state["trace"]), ("unavailable", 7, []))
        stop.assert_called_once_with("job_25", "fast")
        with self.assertRaises(ValueError):
            explore(simulated(), lambda *_: "no")
        with self.assertRaises(ValueError):
            explore(simulated(), None)
        with self.assertRaisesRegex(RuntimeError, "offline"):
            explore(simulated(), Mock(side_effect=RuntimeError("offline")))

    def test_extreme_counts_still_give_probabilities(self):
        rows = [dict(id=f"id{i}", conditions=dict(active=True), results=dict(y=True)) for i in range(512)]
        p = predict(rows, "y", dict(active=True))
        self.assertTrue(0.99 < p < 1)
        for args in (("x", [{}]), ("y", [dict(active=1)]), ("y", [dict(active=True)] * 513)):
            with self.assertRaises(ValueError):
                predict_many(rows, *args)

    def test_strict_shape_size_and_boolean_types(self):
        first = simulated()[0]
        for bad in (None, [first] * 513, [first] * 2, [first | dict(extra="leak")],
                    [first | dict(id="")], [first | dict(results={})], [first | dict(conditions={})],
                    [first | dict(results=dict(fast=0))], [first | dict(conditions=dict(cache=None))],
                    [first | dict(results=dict(cache=True))], [first, first | dict(id="b", results=dict(f=True))],
                    [first | dict(results={f"x{j}": None for j in range(9)})]):
            with self.assertRaises(ValueError):
                discover(bad, budget=0)
        for budget in (True, -1, 9, 2.0, None):
            with self.assertRaises(ValueError):
                discover([], budget=budget)
        for raw in ('{"records":[],"target":"fast"}', '{"records":[],"budget":1,"budget":2}',
                    '{"records":null}', '{"records":[],"answers":null}', " " * (2 * 1024 * 1024) + "{}"):
            with self.assertRaises(ValueError):
                request(StringIO(raw))

    def test_cli_branch_and_offline_replay(self):
        rows = simulated()
        with patch("sys.stdin", StringIO(json.dumps(dict(records=rows)))):
            self.assertEqual(json.loads(call("discover")[1]), discover(rows))
        demo = json.loads(call("discover", "--demo")[1])
        self.assertTrue(demo["simulated"])
        self.assertEqual([s["action"] for s in demo["steps"]], ["ask", "ask", "stop"])
        page = build()
        js, = re.findall("<script>(.*?)</script>", page, re.S)
        self.assertIn("sha256-" + b64encode(sha256(js.encode()).digest()).decode(), page)
        replay = json.loads(re.search(r"const replay = (.*?);", js).group(1))
        self.assertEqual(len(replay), 11)
        for key, frame in replay.items():
            budget, sequence = key.split(":")
            history = [dict(id=key, target="fast", value=bit == "1")
                       for key, bit in zip(("job_25", "job_33"), sequence)]
            expected = discover(rows, budget=int(budget), answers=history)
            self.assertEqual({k: frame[k] for k in expected}, expected)
            self.assertEqual(frame["retry"], 0.5)
            self.assertLess(frame["noise_gain"], 0.01)
            self.assertEqual(frame["action"], "ask" if len(sequence) < int(budget) else "stop")
