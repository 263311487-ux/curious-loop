"""An improving forecast has to survive fresh evidence twice."""

from base64 import b64encode
from copy import deepcopy
from hashlib import sha256
from io import StringIO
import json
import math
import re
from unittest import TestCase
from unittest.mock import patch

from curious.goals import Goals, goals, listen
from curious.progress import simulated
from examples.progress import observe, run
from test_cli import call
from tools import build_progress


def backlog(result):
    return next(r for r in result["profile"] if (r["source"], r["target"]) == ("backlog", "on_time"))


def manual_fit(events, source, target):
    bins = ([], [])
    for a, b in zip(events[::2], events[1::2]):
        bins[a["facts"][source]].append(b["facts"][target])
    return [(sum(bucket) + 1) / (len(bucket) + 2) for bucket in bins]


class ProgressTests(TestCase):
    def test_only_old_experience_changes_and_later_interest_recovers(self):
        new, known = simulated("shift"), simulated("familiar")
        self.assertEqual(new[64:], known[64:])
        self.assertNotEqual(new[:64], known[:64])
        before, after = [goals(items[:192], progress=True) for items in (known, new)]
        self.assertEqual(before["updates"], [])
        self.assertEqual(after["updates"][0]["target"], "on_time")
        for field in ("brier", "baseline_brier", "gain", "hits", "direction"):
            self.assertEqual(backlog(before)[field], backlog(after)[field])
        self.assertLess(backlog(before)["progress"], 0.01)
        self.assertGreater(backlog(after)["progress"], 0.2)
        chosen = goals(new, progress=True)["updates"]
        self.assertEqual([(u["at"], u["target"], u.get("verdict", "ask")) for u in chosen],
                         [(192, "on_time", "ask"), (256, "on_time", "supported"),
                          (256, "retry", "ask"), (320, "retry", "supported")])
        self.assertEqual(goals(known, progress=True)["updates"], chosen[2:])
        for scenario in ("stable", "noise"):
            self.assertEqual(goals(simulated(scenario), progress=True)["updates"], [])

    def test_identical_fits_for_selection_and_future_review_even_after_switch(self):
        events = simulated()
        updates = goals(events, progress=True)["updates"]
        for ask, review in zip(updates[::2], updates[1::2]):
            pos = ask["at"]
            goal = ask["target"]
            self.assertEqual(ask["comparisons"], 6 * 5 * 2 * 5)
            self.assertLessEqual(ask["adjusted_p"], 0.05)
            for key, error, start, field in (("old_p_next_true", "old_brier", pos - 192, ask["source"]),
                                              ("p_next_true", "brier", pos - 128, ask["source"]),
                                              ("baseline_p_next_true", "baseline_brier", pos - 128, goal)):
                model = manual_fit(events[start:start + 64], field, goal)
                self.assertEqual(ask[key], model)
                for row in (ask, review):
                    held_out = events[row["at"] - 64:row["at"]]
                    losses = [(model[a["facts"][field]] - b["facts"][goal]) ** 2
                              for a, b in zip(held_out[::2], held_out[1::2])]
                    self.assertAlmostEqual(row[error], math.fsum(losses) / 32)
                    self.assertEqual(row["score"], min(row["progress"], row["gain"]))

    def test_reverse_or_flat_future_never_rewrites_the_question(self):
        events = simulated()[:256]
        ask, = goals(events[:192], progress=True)["updates"]
        for mode, outcome in (("flip", "rejected"), ("flat", "inconclusive")):
            changed = deepcopy(events)
            for event in changed[193::2]:
                facts = event["facts"]
                facts["on_time"] = mode == "flip" and not facts["on_time"]
            first, review, *_ = goals(changed, progress=True)["updates"]
            self.assertEqual(first, ask)
            self.assertEqual(review["verdict"], outcome)

    def test_two_thresholds_and_history_coverage(self):
        events = simulated()[:192]
        chosen = backlog(goals(events, progress=True))
        self.assertGreater(chosen["progress"], chosen["gain"])
        for threshold, reason in ((chosen["gain"], "selected"), (chosen["gain"] + 1e-9, "below_cost")):
            self.assertEqual(backlog(goals(events, progress=True, cost=threshold))["reason"], reason)
        for offset in (0, 64, 128):
            for key, side in (("backlog", 0), ("on_time", 1)):
                rows = deepcopy(events)
                for item in rows[offset + side:offset + 64:2]:
                    item["facts"][key] = True
                self.assertEqual(backlog(goals(rows, progress=True))["reason"], "weak")

    def test_ties_are_stable_and_only_one_bet_is_open(self):
        rows = simulated()[:192]
        for r in rows:
            r["facts"]["alias"] = r["facts"]["backlog"]
        result = goals(rows, progress=True)
        ask, = result["updates"]
        self.assertEqual(ask["source"], "alias")
        self.assertEqual(backlog(result)["reason"], "outscored")
        for r in rows:
            r["facts"] = dict(reversed(list(r["facts"].items())))
        self.assertEqual(result, goals(rows, progress=True))

    def test_replay_matches_live_boundaries_and_does_not_trust_caller_mutations(self):
        records = simulated()
        session = Goals(progress=True)
        history = []
        self.assertEqual(session.profile, [])
        for i, event in enumerate(records, 1):
            updates = session.feed(event)
            self.assertEqual(session.feed(event), [])
            history.extend(deepcopy(updates))
            if updates and updates[-1]["action"] == "ask":
                updates[-1]["old_p_next_true"].clear()
            if session.profile:
                session.profile[0].clear()
            if i in (1, 64, 128, 191, 192, 255, 256, 319, 320):
                replay = goals(records[:i], progress=True)
                self.assertEqual(replay, dict(seen=i, status=session.status, updates=history,
                                              profile=session.profile, cost=0.05))
                if i < 192:
                    self.assertEqual((session.profile, session.status, history), ([], "learning", []))
                else:
                    self.assertEqual(len(session.profile), 30)
        self.assertEqual(backlog(replay)["reason"], "retired")
        self.assertEqual(session.status, "quiet")

    def test_last_possible_bet_and_reserved_review(self):
        events = simulated()
        prefix = [dict(id=f"pre{i}", facts=dict.fromkeys(events[0]["facts"], False)) for i in range(256)]
        out = goals(prefix + events[:256], progress=True)
        self.assertEqual([r["at"] for r in out["updates"]], [448, 512])
        self.assertEqual(out["status"], "complete")
        self.assertEqual(set(r["reason"] for r in out["profile"]), {"complete"})

    def test_mode_and_cost_are_strict_and_ordinary_goals_are_unchanged(self):
        self.assertEqual(goals([]), dict(seen=0, status="learning", updates=[]))
        for bad in (1, "true", None, {}, []):
            with self.assertRaises(ValueError):
                goals([], progress=bad)
        for bad in (True, "0.1", 0, -1, 0.0099, 1.00001, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                Goals(progress=True, cost=bad)
        for payload in (dict(cost=None, progress=True), dict(cost=0.01), dict(profile=[]), dict(progress=1)):
            with patch("sys.stdin", StringIO(json.dumps(dict(events=[], **payload)))):
                self.assertEqual(call("goals")[0], 2)
        self.assertEqual(call("goals", "--demo", "--cost", "0.1")[0], 2)

    def test_cli_stream_and_replay_are_equivalent(self):
        events = simulated()
        expected = goals(events, progress=True, cost=0.18)
        data = "".join(json.dumps(e) + "\n" for e in events)
        stream = StringIO(data)
        first = next(listen(stream, progress=True, cost=0.18))
        self.assertEqual(first, expected["updates"][0])
        self.assertEqual(stream.tell(), len("".join(data.splitlines(True)[:192])))
        with patch("sys.stdin", StringIO(data)):
            code, out, err = call("goals", "--progress", "--stream", "--cost", "0.18")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(list(map(json.loads, out.splitlines())), expected["updates"])
        with patch("sys.stdin", StringIO(json.dumps({"events": events}))):
            self.assertEqual(json.loads(call("goals", "--progress", "--cost", "0.18")[1]), expected)
        with patch("sys.stdin", StringIO('{"events":[],"progress":true}')):
            self.assertEqual(call("goals", "--progress")[0], 2)
        demo = json.loads(call("goals", "--demo", "--progress")[1])
        self.assertEqual([r["at"] for r in demo["updates"]], [192, 256, 256, 320])
        self.assertEqual(json.loads(call("goals", "--demo", "--progress", "--cost", "0.19")[1])["updates"], [])

    def test_measured_cache_replay(self):
        self.assertEqual(list(observe(False))[64:], list(observe(True))[64:])
        self.assertTrue(all(not u["updates"] for u in run(True)))
        ask, review = run(False)
        self.assertEqual(ask["updates"][0]["source"], "key_a")
        self.assertEqual(review["updates"][0]["verdict"], "supported")

    def test_bilingual_offline_replay_uses_real_policy_output_and_integrity_hash(self):
        page = build_progress.build()
        js, = re.findall("<script>(.*?)</script>", page, re.S)
        self.assertIn("sha256-" + b64encode(sha256(js.encode()).digest()).decode(), page)
        data = json.loads(re.search(r"const replay = (.*?);", js).group(1))
        self.assertEqual(set(data), {"shift", "familiar"})
        for name, choices in data.items():
            self.assertEqual(len(choices), 30)
            for cents in (1, 5, 18, 19, 30):
                for frame in choices[cents - 1]:
                    expected = goals(simulated(name)[:frame["seen"]], progress=True, cost=cents / 100)
                    self.assertEqual(frame["updates"], expected["updates"])
                    self.assertEqual(len(frame["profile"]), 3)
                    for row in frame["profile"]:
                        self.assertIn(row, expected["profile"])
