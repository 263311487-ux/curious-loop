"""Cross-session predictions must depend on the evidence available at each turn."""

from base64 import b64encode
from copy import deepcopy
from hashlib import sha256
from io import StringIO
import json
import re
from unittest import TestCase
from unittest.mock import patch

from curious.resume import resume, simulated
from examples.resume import run
from test_cli import call
from tools import build_resume


def flatten(turns):
    return [event for turn in turns for event in turn["events"]]


def updates(turns):
    return [u for i in range(1, len(turns) + 1) for u in resume(turns[:i])["updates"]]


def renamed(turns, prefix):
    return [dict(events=[e | dict(id=prefix + e["id"]) for e in t["events"]]) for t in turns]


class ResumeTests(TestCase):
    def test_ask_freezes_before_new_evidence_and_only_final_actions_are_emitted(self):
        turns = simulated()
        ask, review, reopen, verdict = updates(turns)
        self.assertEqual([r["at"] for r in (ask, review, reopen, verdict)], [192, 256, 384, 448])
        self.assertEqual(ask["comparisons"], 2 * 2 * 29)
        self.assertFalse(ask["reopened"])
        self.assertEqual((ask["direction"], review["verdict"]), ("opposite", "supported"))
        self.assertEqual((reopen["previous_at"], reopen["previous_direction"]), (192, "opposite"))
        self.assertEqual((reopen["direction"], verdict["verdict"]), ("same", "supported"))
        self.assertTrue(reopen["reopened"] and verdict["reopened"])
        before = resume(turns[:-1])
        self.assertEqual(before["pending"], reopen)
        self.assertEqual(before["updates"], [reopen])
        self.assertEqual(resume(turns)["updates"], [verdict])
        for event in turns[-1]["events"][1::2]:
            event["facts"]["on_time"] = not event["facts"]["on_time"]
        self.assertEqual(resume(turns[:-1]), before)
        self.assertEqual(resume(turns)["updates"][0]["verdict"], "rejected")

    def test_boundaries_are_global_even_when_a_pair_straddles_turns(self):
        turns = simulated()
        events = flatten(turns)
        expected = updates(turns)
        for stride in (17, 59, 128, 311, 448):
            split = [dict(events=events[i:i + stride]) for i in range(0, len(events), stride)]
            self.assertEqual(updates(split), expected)
        self.assertEqual(resume([dict(events=events[:191])])["status"], "learning")
        self.assertEqual(resume([dict(events=events[:255])])["status"], "waiting")

    def test_no_second_reopening_even_after_512_and_a_second_change(self):
        turns = simulated()
        extended = turns + renamed(simulated("stable")[1:], "late_")
        self.assertEqual(updates(extended), updates(turns))
        delayed = turns[:4] + renamed(simulated("stable")[1:5], "filler_") + turns[4:]
        first, review, second, last = updates(delayed)
        self.assertEqual((first["at"], review["at"], second["at"], last["at"]), (192, 256, 640, 704))
        self.assertTrue(second["reopened"])
        self.assertEqual(last["verdict"], "supported")

    def test_early_reversal_and_a_single_batch_do_not_reopen(self):
        turns = simulated()
        # Two changed batches at 256 and 320, just 128 events since first asking.
        early = turns[:3] + turns[4:6]
        self.assertEqual([r["action"] for r in updates(early)], ["ask", "review"])
        self.assertEqual(resume(early)["updates"], [])
        self.assertEqual(resume(turns[:5])["updates"], [])
        self.assertEqual(len(updates(simulated("stable"))), 2)

    def test_reopening_needs_24_training_hits_even_with_strong_selection(self):
        for n in (23, 24):
            turns = simulated()
            rows = turns[4]["events"]
            for i, (x, y) in enumerate(zip(rows[::2], rows[1::2])):
                y["facts"]["on_time"] = x["facts"]["backlog"] == (i < n)
            self.assertEqual(len(resume(turns[:6])["updates"]), int(n >= 24))

    def test_dismiss_cancels_by_source_or_target_without_muting_other_pairs(self):
        turns = simulated()
        for name in ("backlog", "on_time"):
            history = turns[:3] + [dict(dismiss=name)]
            state = resume(history)
            self.assertIsNone(state["pending"])
            self.assertEqual(state["dismissed"], [name])
            self.assertEqual(state["updates"], [dict(action="dismissed", target=name, at=192)])
            self.assertEqual(resume(history + [history[-1]])["updates"], [])
            self.assertEqual(updates(history + turns[3:])[2:], [])
        for event in flatten(turns):
            event["facts"]["alias"] = event["facts"]["backlog"]
        partial = turns[:1] + [dict(dismiss="alias")] + turns[1:3]
        self.assertEqual(resume(turns[:3])["pending"]["source"], "alias")
        self.assertEqual(resume(partial)["pending"]["source"], "backlog")
        self.assertEqual(resume(turns[:3] + [dict(dismiss="backlog")])["pending"]["source"], "alias")

    def test_retries_conflicts_and_schema_validation(self):
        turns = simulated()[:3]
        saved = deepcopy(turns)
        state = resume(turns)
        for t in (turns[0], turns[-1], dict(events=[])):
            self.assertEqual(resume(turns + [t]), state | dict(updates=[]))
        row = turns[0]["events"][0]
        flag = row["facts"]["backlog"]
        for facts in (dict(backlog=flag), row["facts"] | dict(backlog=int(flag)),
                      row["facts"] | dict(backlog=not flag)):
            with self.assertRaises(ValueError):
                resume(turns + [dict(events=[row | dict(facts=facts)])])
        for bad in (None, {}, [dict(dismiss="backlog")], turns + [dict(dismiss="unknown")],
                    turns + [dict(events=[], dismiss="on_time")], [dict(events=[row] * 513)],
                    [dict(events=[])] * 65):
            with self.assertRaises(ValueError):
                resume(bad)
        self.assertEqual(turns, saved)

    def test_capacity_finishes_last_review_and_suppresses_further_questions(self):
        turns = [dict(events=[dict(id=f"e{i}", facts=dict(backlog=False, on_time=False))
                              for i in range(k, k + 64)]) for k in range(0, 1792, 64)]
        turns += simulated()[:4]
        self.assertEqual(resume(turns[:-1])["pending"]["review_at"], 2048)
        end = resume(turns)
        self.assertEqual((end["seen"], end["status"], end["pending"]), (2048, "complete", None))
        self.assertEqual(end["updates"][0]["verdict"], "supported")
        self.assertEqual(resume(turns + [turns[-1]])["updates"], [])
        with self.assertRaises(ValueError):
            resume(turns + [simulated()[4]])

    def test_last_turn_always_accepts_explicit_dismissal(self):
        rows = flatten(simulated()[:3])
        for r in rows:
            r["facts"]["other"] = True
        turns = [dict(events=[r]) for r in rows[:62]] + [dict(events=rows[62:])]
        self.assertEqual(resume(turns)["status"], "waiting")
        state = resume(turns + [dict(dismiss="other")])
        self.assertEqual((state["status"], state["dismissed"], state["pending"]), ("complete", ["other"], None))

    def test_cli_stdin_and_demo(self):
        turns = simulated()[:6]
        with patch("sys.stdin", StringIO(json.dumps(dict(turns=turns)))):
            self.assertEqual(json.loads(call("resume")[1]), resume(turns))
        for data in ('{"turns":[],"turns":[]}', '{"events":[]}', '{"turns":[],"cost":0.1}'):
            with patch("sys.stdin", StringIO(data)):
                self.assertEqual(call("resume")[0], 2)
        self.assertEqual(call("resume", "--show")[0], 2)
        for name, count in (("reverse", 4), ("stable", 2), ("dismiss", 2)):
            data = json.loads(call("resume", "--demo", name)[1])
            self.assertTrue(data["simulated"])
            self.assertEqual(sum(len(t["updates"]) for t in data["turns"]), count)

    def test_measured_cache_hits(self):
        actions = [u for s in run() for u in s["updates"]]
        self.assertEqual([(r["source"], r["target"], r["direction"]) for r in actions[::2]],
                         [("key_a", "cache_hit", "same"), ("key_a", "cache_hit", "opposite")])
        self.assertEqual([(r["hits"], r["verdict"]) for r in actions[1::2]], [(32, "supported")] * 2)
        self.assertEqual([u["action"] for s in run(True) for u in s["updates"]], ["ask", "dismissed"])

    def test_offline_page_is_exact_prefix_replay_with_pinned_script(self):
        page = build_resume.build()
        js, = re.findall("<script>(.*?)</script>", page, re.S)
        self.assertIn("sha256-" + b64encode(sha256(js.encode()).digest()).decode(), page)
        data = json.loads(re.search(r"const replay = (.*?);", js).group(1))
        self.assertEqual(set(data), {"reverse", "stable", "dismiss"})
        for name, path in data.items():
            self.assertEqual([r["seen"] for r in path], [192, 256, 320, 384, 448])
            for i, frame in enumerate(path, 4 if name == "dismiss" else 3):
                hits = frame.pop("same_hits", None)
                self.assertEqual(frame, resume(simulated(name)[:i]))
                expected = 2 if name == "stable" or frame["seen"] < 320 else 30
                self.assertEqual(hits, None if frame["updates"] and frame["dismissed"] else expected)
