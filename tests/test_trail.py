"""A follow-up must come from the original comparison and later evidence."""

from copy import deepcopy
from io import BytesIO, StringIO
import json
from unittest import TestCase
from unittest.mock import patch

from curious.trail import LIMIT, demo, request, trail
from examples.trail import run
from test_cli import call
from test_gap import builds


def event(key, cache, batch, fast):
    return dict(id=key, conditions=dict(cache=cache, batch=batch), results=dict(fast=fast))


class TrailTests(TestCase):
    def setUp(self):
        self.first = dict(records=builds())
        self.a = event("a", True, False, True)
        self.b = event("b", False, True, False)

    def test_empty_short_repeated_and_uninformative_turns(self):
        self.assertEqual(trail([]), dict(at=0, action="quiet", map=[], records=0, dismissed=[]))
        rows = self.first["records"]
        turns = [dict(records=rows[:-1]), dict(records=[rows[-1]])]
        self.assertEqual(trail(turns[:1])["action"], "quiet")
        ask = trail(turns)
        self.assertEqual((ask["action"], ask["opened"], ask["target"]), ("ask", 2, "fast"))
        self.assertEqual(ask["conditions"], self.a["conditions"])
        for batch in ([], rows, [event("new", True, True, True)]):
            quiet = trail(turns + [dict(records=batch)])
            self.assertEqual((quiet["at"], quiet["action"]), (3, "quiet"))
            self.assertEqual(quiet["map"], ask["map"])
            self.assertNotIn("question", quiet)

    def test_each_prefix_stands_alone_and_both_orders_agree(self):
        for a, b in ((self.a, self.b), (self.b, self.a)):
            history = [self.first, dict(records=[a, a])]
            saved = deepcopy(history)
            follow = trail(history)
            self.assertEqual(history, saved)
            self.assertEqual(follow["action"], "follow")
            self.assertEqual(follow["conditions"], b["conditions"])
            self.assertEqual(follow["records"], 17)
            self.assertEqual(trail(history + [dict(records=[a])])["action"], "quiet")
            review = trail(history + [dict(records=[b])])
            self.assertEqual((review["leader"], review["model"], review["weight"]),
                             ("cache", "first", 0.9025))
            self.assertEqual(review["map"], trail([self.first, dict(records=[b, a])])["map"])
            self.assertEqual(trail(history), follow)

    def test_same_setting_can_accumulate_conflicting_votes_and_review_is_a_snapshot(self):
        turns = [self.first, dict(records=[self.a]), dict(records=[event("c", True, False, False)])]
        self.assertEqual(trail(turns)["action"], "quiet")
        turns.append(dict(records=[self.b]))
        review = trail(turns)
        self.assertEqual(review["action"], "review")
        self.assertIsNone(review["leader"])
        self.assertIsNone(review["weight"])
        later = trail(turns + [dict(records=[event("d", True, False, True)])])
        self.assertEqual(later["action"], "quiet")
        self.assertEqual(review["map"], later["map"])

    def test_many_votes_have_stable_weights(self):
        rows = [event(f"x{i}", True, False, True) for i in range(495)]
        result = trail([self.first, dict(records=rows + [self.b])])
        self.assertAlmostEqual(result["weight"], 0.95)
        self.assertEqual(result["leader"], "cache")

    def test_demo_and_real_writer(self):
        paths = demo()
        for suffix, leader in zip(("10", "01", "11", "00"), ("cache", "batch", "either", "both")):
            path = paths[suffix]
            self.assertEqual(path[:2], paths["10"][:2])
            self.assertEqual([s["action"] for s in path], ["ask", "quiet", "follow", "review"])
            self.assertEqual(path[-1]["leader"], leader)
            self.assertEqual(path[-1]["weight"], 0.9025)
        self.assertEqual([s["action"] for s in paths["dismiss"]], ["ask", "dismissed", "quiet", "quiet"])
        sample = list(run())
        self.assertEqual([s["action"] for s in sample], ["ask", "quiet", "follow", "review"])
        self.assertEqual(sample[-1]["target"], "quoted")
        self.assertEqual(sample[-1]["model"], "or")

    def test_other_fields_must_match_including_for_inverted_rules(self):
        for row in self.first["records"]:
            row["conditions"]["cache"] = not row["conditions"]["cache"]
            row["conditions"]["extra"] = True
        state = trail([self.first])
        self.assertIn("not cache", state["rules"])
        a, b = [c["conditions"] for c in state["comparisons"]]
        data = [self.first, dict(records=[dict(self.a, conditions=a | dict(extra=False))])]
        self.assertEqual(trail(data)["action"], "quiet")
        data.append(dict(records=[dict(self.a, id="real", conditions=a)]))
        self.assertEqual(trail(data)["conditions"], b)
        data.append(dict(records=[dict(self.b, conditions=b)]))
        self.assertEqual(trail(data)["leader"], state["rules"][0])

    def test_two_unseen_cases_required_including_outside_the_fit(self):
        old = dict(records=[self.a] + builds(64))
        self.assertEqual(trail([old])["action"], "quiet")
        for i, row in enumerate(old["records"]):
            row["results"]["fast"] = i % 4 < 2
        self.assertEqual(trail([old])["map"], [])

    def test_simultaneous_targets_and_scoped_dismissal(self):
        for row in self.first["records"] + [self.a, self.b]:
            row["results"]["slow"] = not row["results"]["fast"]
        initial = trail([self.first])
        self.assertEqual(initial["target"], "fast")
        self.assertEqual(len(initial["map"]), 2)
        turns = [self.first, dict(dismiss="fast")]
        self.assertEqual(trail(turns)["action"], "dismissed")
        self.assertEqual(trail(turns + turns[-1:])["action"], "quiet")
        resumed = trail(turns + [dict(records=[self.a])])
        self.assertEqual(resumed["target"], "slow")
        self.assertEqual(resumed["action"], "follow")
        self.assertEqual(resumed["dismissed"], ["fast"])
        self.assertEqual(len(resumed["map"]), 1)
        both = trail([self.first, dict(records=[self.a, self.b])])
        self.assertEqual([item["stage"] for item in both["map"]], ["review", "review"])

    def test_invalid_turns_ids_schema_and_types(self):
        for bad in (None, {}, [None], [{}], [dict(dismiss="fast")], [dict(records=[])] * 65,
                    [self.first] * 33, [self.first, dict(dismiss="absent")],
                    [self.first, dict(dismiss=1)], [dict(self.first, dismiss="fast")],
                    [dict(records=[self.a, dict(self.a, results=dict(fast=1))])],
                    [self.first, dict(records=[dict(self.a, id="run1")])],
                    [self.first, dict(records=[dict(self.a, results=dict(other=True))])]):
            with self.subTest(bad=str(bad)[:48]), self.assertRaises(ValueError):
                trail(bad)

    def test_cli_and_strict_json(self):
        payload = json.dumps(dict(turns=[self.first]))
        with patch("sys.stdin", StringIO(payload)):
            code, out, err = call("trail")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(json.loads(out), trail([self.first]))
        self.assertEqual(json.loads(call("trail", "--demo")[1])["paths"], demo())
        self.assertEqual(call("trail", "--show")[0], 2)
        for raw in (b'{"turns":[],"extra":1}', b'{"turns":[],"turns":[]}', b"[]" + b" " * LIMIT):
            with self.assertRaises(ValueError):
                request(BytesIO(raw))
