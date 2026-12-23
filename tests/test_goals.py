"""Check forward-only discovery, the exact test and all paths to silence."""

from base64 import b64encode
from copy import deepcopy
from hashlib import sha256
from io import BytesIO, StringIO
from itertools import permutations, product
import json
import re
from unittest import TestCase
from unittest.mock import patch

from curious.goals import Goals, _estimate, _tail, goals, listen, simulated
from examples.goals import run
from test_cli import call
from tools import build_goals


def stream(events):
    return StringIO("".join(json.dumps(event) + "\n" for event in events))


class GoalTests(TestCase):
    def test_unseen_suffix_never_affects_a_decision(self):
        stable, switch = simulated("stable"), simulated("switch")
        self.assertEqual(stable[:64], switch[:64])
        ask, = goals(stable[:64])["updates"]
        self.assertEqual((ask["source"], ask["target"], ask["direction"]), ("cache_warm", "fast", "same"))
        self.assertEqual((ask["hits"], ask["comparisons"]), (30, 168))
        self.assertLessEqual(ask["adjusted_p"], 0.05)
        self.assertGreaterEqual(ask["loo_gain"], ask["min_gain"])
        self.assertEqual(goals(switch[:63])["status"], "learning")
        self.assertEqual(goals(switch[:127])["status"], "waiting")
        for records in (switch, stable):
            history = goals(records)["updates"]
            self.assertEqual(history[0], ask)
            for i in range(len(records) + 1):
                self.assertEqual(goals(records[:i])["updates"], [u for u in history if u["at"] <= i])
        first, review, second, final = goals(switch)["updates"]
        self.assertEqual([u["at"] for u in (first, review, second, final)], [64, 128, 128, 192])
        self.assertEqual((review["verdict"], second["direction"], final["verdict"]),
                         ("rejected", "opposite", "supported"))
        self.assertEqual((second["source"], second["target"]), ("backlog", "on_time"))
        self.assertEqual(goals(stable)["updates"][1]["verdict"], "supported")
        self.assertEqual(len(goals(stable)["updates"]), 2)
        self.assertEqual(goals(simulated("noise"))["updates"], [])

    def test_score_uses_only_the_frozen_probabilities_on_the_following_pairs(self):
        records = simulated("switch")
        updates = goals(records)["updates"]
        for u, v in zip(updates[::2], updates[1::2]):
            self.assertEqual((v["asked_at"], v["at"]), (u["at"], u["review_at"]))
            block = [r["facts"] for r in records[u["at"]:v["at"]]]
            for field, forecast, error in ((u["source"], "p_next_true", "brier"),
                                            (u["target"], "baseline_p_next_true", "baseline_brier")):
                losses = [(u[forecast][a[field]] - b[u["target"]]) ** 2 for a, b in zip(block[::2], block[1::2])]
                self.assertAlmostEqual(v[error], sum(losses) / 32)
            self.assertAlmostEqual(v["gain"], v["baseline_brier"] - v["brier"])

    def test_conditional_tail_matches_direct_label_permutations(self):
        for split in (0, 1, 3, 5):
            pairs = [(True, False), (True, True), (False, False), (False, True), (True, True)]
            groups = pairs[:split], pairs[split:]
            for sign in (True, False):
                coded = [[(x == sign, y) for x, y in g] for g in groups]
                assignments = [permutations(y for _, y in g) for g in coded]
                xs = [x for g in coded for x, _ in g]
                obs = sum(x == y for g in coded for x, y in g)
                scores = [sum(x == y for x, y in zip(xs, left + right))
                          for left, right in product(*assignments)]
                self.assertAlmostEqual(_tail(coded), sum(s >= obs for s in scores) / len(scores))

    def test_leave_one_out_matches_refitting_without_the_pair(self):
        xs = [i % 3 == 1 for i in range(32)]
        ys = [i % 5 < 2 for i in range(32)]
        models, loss = _estimate(xs, ys)
        errors = []
        for i, x in enumerate(xs):
            values = [ys[j] for j in range(32) if xs[j] == x and j != i]
            pred = (sum(values) + 1) / (len(values) + 2)
            errors.append((pred - ys[i]) ** 2)
            self.assertAlmostEqual(models[x], (sum(values) + 1 + ys[i]) / (len(values) + 3))
        self.assertAlmostEqual(loss, sum(errors) / 32)

    def test_same_state_is_not_a_new_prediction_and_edges_are_retired(self):
        records = [dict(id=f"e{i}", facts=dict(x=i % 4 < 2, copy=i % 4 < 2)) for i in range(512)]
        self.assertEqual(goals(records), dict(seen=512, status="complete", updates=[]))
        for i, item in enumerate(records):
            item["facts"]["copy"] = i % 8 < 4 if i % 2 == 0 else (i % 4 < 2) == (i < 64)
        self.assertEqual([u["action"] for u in goals(records)["updates"]], ["ask", "review"])
        self.assertEqual(goals(records)["updates"][-1]["verdict"], "rejected")
        for i, item in enumerate(records):
            if i < 448:
                item["facts"]["copy"] = False
        self.assertEqual(goals(records)["updates"], [])
        self.assertEqual(goals([]), dict(seen=0, status="learning", updates=[]))

    def test_final_question_has_a_review_and_cannot_trigger_an_eighth(self):
        events = simulated("switch")
        pre = [dict(id=f"p{i}", facts=dict.fromkeys(events[0]["facts"], False)) for i in range(384)]
        result = goals(pre + events[:128])
        self.assertEqual([u["at"] for u in result["updates"]], [448, 512])
        self.assertEqual(result["status"], "complete")

    def test_no_support_for_constant_holdout_or_a_proxy_of_the_target(self):
        records = simulated("switch")[:128]
        for i in range(64, 128, 2):
            records[i]["facts"]["cache_warm"] = i < 116
            records[i + 1]["facts"]["fast"] = True
        review = goals(records)["updates"][1]
        self.assertGreater(review["gain"], 0.05)
        self.assertEqual((review["hits"], review["verdict"]), (26, "inconclusive"))
        for i in range(64, 128, 2):
            flag = i % 4 == 0
            records[i]["facts"].update(cache_warm=flag, fast=flag)
            records[i + 1]["facts"]["fast"] = flag
        review = goals(records)["updates"][1]
        self.assertEqual((review["hits"], review["review_p"], review["verdict"]), (32, 1, "inconclusive"))
        for i in range(64, 128, 2):
            records[i]["facts"]["cache_warm"] = False
        self.assertEqual(goals(records)["updates"][1]["verdict"], "inconclusive")

    def test_real_python_cache_outcomes(self):
        for mode, verdict in (("pinned", "supported"), ("random", "rejected"), ("repeat", "inconclusive")):
            ask, review = run(mode)
            self.assertEqual((ask["source"], ask["target"]), ("key_a", "cache_hit"))
            self.assertEqual(review["verdict"], verdict)

    def test_session_copies_evidence_and_cannot_be_changed_by_editing_updates(self):
        session = Goals()
        records = simulated("switch")
        original = deepcopy(records)
        for item in records[:64]:
            result = session.feed(item)
            self.assertEqual(session.feed(item), [])
            item["facts"].clear()
        result[0]["p_next_true"][0] = 99
        for item in records[64:128]:
            updates = session.feed(item)
        self.assertEqual(updates, goals(original[:128])["updates"][1:])
        self.assertEqual(session.seen, 128)
        self.assertEqual(goals(original + original), goals(original))
        for record in (dict(id="job_1", facts=original[3]["facts"]), dict(id="x", facts={"other": True}),
                       dict(id="x", facts={"a": 1}), {"id": "x", "facts": {}, "target": "x"}):
            with self.assertRaises(ValueError):
                session.feed(record)
        self.assertEqual(session.seen, 128)
        with self.assertRaises(ValueError):
            goals(original * 3)

    def test_stream_emits_before_reading_more_and_cli_matches_batch(self):
        events = simulated("switch")
        source = stream(events)
        it = listen(source)
        self.assertEqual(next(it)["at"], 64)
        self.assertEqual(source.tell(), len(stream(events[:64]).getvalue()))
        self.assertEqual(next(it)["action"], "review")
        pos = source.tell()
        self.assertEqual(next(it)["action"], "ask")
        self.assertEqual(source.tell(), pos)
        with patch("sys.stdin", stream(events)):
            code, body, error = call("goals", "--stream")
        self.assertEqual((code, error), (0, ""))
        self.assertEqual(list(map(json.loads, body.splitlines())), goals(events)["updates"])
        with patch("sys.stdin", BytesIO(json.dumps(dict(events=events)).encode("utf-8-sig"))):
            self.assertEqual(json.loads(call("goals")[1]), goals(events))
        self.assertEqual(json.loads(call("goals", "--demo")[1]), dict(simulated=True, scenario="switch", **goals(events)))
        for raw in ('{"events":[],"events":[]}', '{"events":[],"target":"fast"}', '{"events":{}}',
                    " " * (1024 * 1024) + '{"events":[]}', '[]'):
            with patch("sys.stdin", StringIO(raw)):
                self.assertEqual(call("goals")[0], 2)
        with self.assertRaises(ValueError):
            list(listen(StringIO(" " * 16385 + "\n")))

    def test_page_contains_only_the_precomputed_prefixes(self):
        page = build_goals.build()
        self.assertNotIn("{{REPLAY}}", page)
        js, = re.findall("<script>(.*?)</script>", page, re.S)
        self.assertIn("sha256-" + b64encode(sha256(js.encode()).digest()).decode(), page)
        data = json.loads(re.search(r"const replay = (.*?);", js).group(1))
        self.assertEqual(set(data), {"switch", "stable", "noise"})
        for scenario, steps in data.items():
            self.assertEqual(steps, [goals(simulated(scenario)[:n]) for n in (64, 128, 192)])
