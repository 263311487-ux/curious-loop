"""Delayed credit, stopping and opt-in learning across all four demo branches."""

from base64 import b64encode
from copy import deepcopy
from hashlib import sha256
import io
import json
from math import inf, nan
import re
from unittest import TestCase
from unittest.mock import patch

from curious import drive, learning
from examples.learning import simulate
from test_cli import call
from tools import build_learning


def offer(topic, cost=0.04):
    return dict(topic=topic, context=dict(x=True), cost=cost)


def lesson(t, topic="A", y=False):
    sample = dict(id=f"sample_{t}", before=0.5, after=1.0, outcome=y)
    return dict(round=t, topic=topic, check_id=f"checked_{t}", samples=[sample])


class Learning(TestCase):
    def test_same_candidates_different_past_changes_next_choice(self):
        for y, index in ((True, 0), (False, 1)):
            ex = dict(round=3, lessons=[lesson(1, "A", y), lesson(2, "B", not y)])
            snapshot = deepcopy(ex)
            d = drive.decide([], [offer("A"), offer("B")], experience=ex)
            self.assertEqual(d["index"], index)
            self.assertEqual(ex, snapshot)
            self.assertEqual(d["learning"]["B"]["progress"], -0.375 if y else 0.125)

    def test_decay_and_equal_weight_per_check(self):
        older = lesson(1, y=True)
        newer = lesson(5)
        newer["samples"] += [dict(newer["samples"][0], id=f"extra_{i}") for i in range(31)]
        row = learning.profile(dict(round=6, lessons=[older, newer]), ["A"])["A"]
        self.assertAlmostEqual(row["progress"], (0.25 * 0.5 - 0.75) / 2.5)
        self.assertEqual(row["mode"], "pause")

    def test_pause_revisit_and_recovery(self):
        ex = dict(round=3, lessons=[lesson(1), lesson(2)])
        stopped = drive.decide([], [offer("A")], experience=ex)
        self.assertEqual((stopped["action"], stopped["reason"]), ("stop", "no_progress"))
        self.assertEqual(drive.decide([], [offer("A")], experience=dict(ex, round=9)), stopped | {
            "learning": learning.profile(dict(ex, round=9), ["A"])})
        retry = drive.decide([], [offer("A")], experience=dict(ex, round=10))
        self.assertEqual(retry["learning"]["A"]["mode"], "revisit")
        self.assertEqual(retry["action"], "check")
        ex = dict(round=20, lessons=ex["lessons"] + [lesson(19, y=True)])
        self.assertEqual(drive.decide([], [offer("A")], experience=ex)["learning"]["A"]["mode"], "follow")

    def test_novelty_and_revisit_never_override_information_or_cost_limits(self):
        ex = dict(round=11, lessons=[lesson(1), lesson(10, "B", True)])
        d = drive.decide([], [offer("B"), offer("A"), offer("C", 1.1)], experience=ex)
        self.assertEqual(d["index"], 1)
        self.assertNotIn("C", d["learning"])
        self.assertEqual(drive.decide([], [offer("B"), offer("C")], experience=ex)["index"], 1)
        self.assertEqual(drive.decide([], [offer("A")], 0, experience=ex)["reason"], "budget")
        self.assertEqual(drive.decide([], [offer("A", 1)], experience=ex)["reason"], "low_gain")
        self.assertEqual(drive.decide([], [], experience=ex)["reason"], "no_candidates")

    def test_input_order_and_legacy_result(self):
        offers = [offer("A"), offer("B", 0.01)]
        legacy = drive.decide([], offers)
        self.assertNotIn("learning", legacy)
        d = drive.decide([], offers, experience=dict(round=1, lessons=[]))
        self.assertEqual(d.pop("learning")["B"], dict(mode="try", checks=0, progress=None))
        self.assertEqual(d, legacy)
        self.assertEqual(d["index"], 1)

    def test_reject_future_results_duplicate_credit_and_invalid_forecasts(self):
        row = lesson(1)
        other = lesson(2)
        s = row["samples"][0]
        cases = [None, [], {}, dict(round=1, lessons=[], score=0.5), dict(round=True, lessons=[]),
                 dict(round=1, lessons=[row]), dict(round=2, lessons=[other]),
                 dict(round=4, lessons=[other, row]), dict(round=99, lessons=[lesson(i + 1) for i in range(65)])]
        for bad in (dict(other, samples=[]), dict(other, topic="bad tag"), dict(other, check_id=s["id"]),
                    dict(other, samples=[s]), dict(other, round=True), dict(other, round=1),
                    dict(other, samples=[s] * 33), dict(other, score=0.25)):
            cases.append(dict(round=3, lessons=[row, bad]))
        for field, value in (("id", row["check_id"]), ("id", "a b"), ("before", True), ("after", inf),
                             ("after", nan), ("before", "0.5"), ("after", -0.01), ("before", 1.1),
                             ("outcome", 1), ("score", 0.5)):
            cases.append(dict(round=2, lessons=[dict(row, samples=[s | {field: value}])]))
        for data in cases:
            with self.subTest(data=data), self.assertRaises(ValueError):
                learning.profile(data, ["A"])

    def test_forecasts_have_no_answers_and_use_only_selected_topic(self):
        checked = dict(topic="A", context=dict(x=False), outcome=True)
        history = [dict(checked, topic="B", context=dict(z=True))] * 512
        samples = learning.forecast_pair(history, checked, {"future": dict(x=True)})
        self.assertEqual(samples, [dict(id="future", before=0.5,
                                        after=drive.predict([checked], "A", dict(x=True)))])
        for bad in ({}, {"bad name": dict(x=True)}, {"sample": dict(x=True, outcome=True)},
                    {"sample": dict(x=1)}, {"sample": dict(y=True)}):
            with self.assertRaises(ValueError):
                learning.forecast_pair(history, checked, bad)

    def test_cli_and_real_counterfactuals(self):
        data = dict(observations=[], candidates=[offer("A"), offer("B")],
                    experience=dict(round=2, lessons=[lesson(1)]))
        with patch("sys.stdin", io.StringIO(json.dumps(data))):
            code, text, err = call("drive")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(json.loads(text), drive.decide(**data))
        with patch("sys.stdin", io.StringIO(json.dumps(dict(data, experience=None)))):
            self.assertEqual(call("drive")[0], 2)
        self.assertEqual(json.loads(call("drive", "--learn-demo")[1]), learning.demo())
        page = build_learning.build()
        script, = re.findall(r"<script>(.*?)</script>", page, re.S)
        digest = b64encode(sha256(script.encode()).digest()).decode()
        self.assertIn(f"script-src 'sha256-{digest}'", page)
        self.assertNotIn("{{REPLAY}}", page)
        replay = build_learning.replay()
        self.assertIn(json.dumps(replay), script)
        self.assertAlmostEqual(replay["before"], 0.5)
        self.assertAlmostEqual(replay["after"], 0.095, places=4)
        for code, topic in {"00": "B", "01": "A", "10": "B", "11": "A"}.items():
            case = replay["cases"][code]
            self.assertEqual(case["choice"], topic)
            events = list(simulate(*(x == "1" for x in code)))
            self.assertEqual([e[1] for e in events], ["A", "B", topic])
            for name, y in zip("ab", code):
                self.assertAlmostEqual(case[name], 0.25 - (replay["after"] - int(y)) ** 2)
