"""Exercise the live path, including the interval before future evidence exists."""

from base64 import b64encode
from copy import deepcopy
from hashlib import sha256
import io
import json
import re
from unittest import TestCase
from unittest.mock import patch

from curious.watch import Watch, listen, simulated, watch
from test_cli import call
from tools import build_watch


def flag_events(values):
    return [dict(id=f"e{i}", facts=dict(ready=x)) for i, x in enumerate(values)]


class WatchTests(TestCase):
    def test_ask_precedes_answer_and_question_is_identical_for_opposite_futures(self):
        stable, burst, shift = map(simulated, ("stable", "burst", "shift"))
        self.assertEqual(watch(stable)["updates"], [])
        self.assertEqual(burst[:96], shift[:96])
        prefix = watch(shift[:96])
        ask, = prefix["updates"]
        self.assertEqual(prefix["status"], "waiting")
        self.assertEqual(ask["at"], 96)
        self.assertEqual(ask["fields"], ["cache_hit", "fast"])
        self.assertEqual(ask["reference"], [30, 32])
        self.assertEqual(ask["recent"], [2, 16])
        self.assertEqual(ask["review_at"], 112)
        self.assertEqual(ask["comparisons"], 27)
        for events, verdict in ((shift, "persisted"), (burst, "not_repeated")):
            for i in range(113):
                result = watch(events[:i])
                self.assertEqual(result["seen"], i)
                if i < 96:
                    self.assertEqual(result["updates"], [])
                elif i < 112:
                    self.assertEqual(result["updates"], [ask])
                else:
                    first, last = result["updates"]
                    self.assertEqual(first, ask)
                    self.assertEqual(last["verdict"], verdict)
                    self.assertEqual(last["at"], ask["review_at"])

    def test_review_is_a_frozen_prediction_with_an_ambiguous_region(self):
        for matches in (0, 8, 9, 11, 12, 16):
            events = flag_events([False] * 64 + [True] * 16 + [False] * matches + [True] * (16 - matches))
            ask, review = watch(events)["updates"]
            self.assertEqual(ask["expectation"], "ready=false")
            self.assertEqual(ask["predicted_exceptions_at_least"], 8)
            self.assertEqual(review["observed"], [matches, 16])
            self.assertEqual(review["prediction_met"], matches <= 8)
            self.assertEqual(review["verdict"], "persisted" if matches <= 8
                             else "not_repeated" if matches >= 12 else "insufficient")

    def test_a_burst_straddling_the_question_can_meet_the_count_and_then_subside(self):
        prefix = [False] * 72 + [True] * 8
        for tail_hits in (0, 4, 5, 8):
            # Always eight exceptions overall. Change only their order.
            fresh = [False] * (8 - tail_hits) + [True] * 8 + [False] * tail_hits
            ask, review = watch(flag_events(prefix + fresh))["updates"]
            self.assertEqual(ask["at"], 80)
            self.assertEqual(review["observed"], [8, 16])
            self.assertEqual(review["last_eight"], [tail_hits, 8])
            self.assertTrue(review["prediction_met"])
            self.assertEqual(review["verdict"], "persisted" if tail_hits <= 4 else "insufficient")

    def test_one_episode_never_switches_or_retries_and_reserves_the_last_block(self):
        for start in (64, 480, 496):
            events = flag_events([True] * start + [False] * (512 - start))
            out = watch(events)
            self.assertEqual(len(out["updates"]), 0 if start == 496 else 2)
            self.assertEqual(out["status"], "quiet" if start == 496 else "reviewed")
            if start != 496:
                self.assertEqual([x["at"] for x in out["updates"]], [start + 16, start + 32])

    def test_first_and_second_batches_have_separate_roles(self):
        balanced = [True, False] * 16
        for values in (balanced + [True] * 32, [True] * 32 + balanced):
            result = watch(flag_events(values + [False] * 64))
            self.assertEqual((result["status"], result["updates"]), ("quiet", []))

    def test_inverted_relationship_and_deterministic_ties(self):
        events = simulated("shift")
        for e in events:
            flags = e["facts"]
            flags["fast"] = not flags["fast"]
        ask, _ = watch(events)["updates"]
        self.assertIn("!=", ask["expectation"])
        events = flag_events([True] * 64 + [False] * 32)
        for e in events:
            e["facts"]["another"] = e["facts"]["ready"]
        result = watch(events)
        self.assertEqual(result["updates"][0]["fields"], ["another"])
        self.assertEqual(result["updates"][0]["comparisons"], 54)
        for e in events:
            e["facts"] = dict(reversed(list(e["facts"].items())))
        self.assertEqual(result, watch(events))

    def test_disqualified_rules_still_count_toward_the_search(self):
        events = flag_events([True] * 64 + [False] * 32)
        for i, e in enumerate(events):
            e["facts"]["constant"] = i < 32
        ask, _ = watch(events)["updates"]
        self.assertEqual(ask["comparisons"], 54)
        self.assertEqual(ask["fields"], ["ready"])

    def test_duplicate_or_mutated_events(self):
        events = simulated("shift")
        original = deepcopy(events)
        session = Watch()
        updates = []
        for e in events:
            message = session.feed(e)
            if message:
                updates.append(message)
            self.assertIsNone(session.feed(e))
            e["facts"]["fast"] = not e["facts"]["fast"]
            with self.assertRaisesRegex(ValueError, "reused"):
                session.feed(e)
        self.assertEqual(session.seen, 112)
        self.assertEqual(updates, watch(original)["updates"])

    def test_reject_invalid_shape_before_changing_state(self):
        session = Watch()
        e = dict(id="event", facts=dict(x=True))
        for invalid in (None, {}, dict(e, answer=True), dict(e, facts={}), dict(e, id="two words"),
                        dict(e, id="x" * 65), dict(e, id=1), dict(e, facts=dict(x=1)),
                        dict(e, facts={"x y": True}), dict(e, facts={"x": "true"}),
                        dict(e, facts={f"f{i}": False for i in range(9)})):
            with self.assertRaises(ValueError):
                session.feed(invalid)
            self.assertEqual(session.seen, 0)
        session.feed(e)
        with self.assertRaises(ValueError):
            session.feed(dict(id="e2", facts=dict(y=True)))
        self.assertEqual(session.seen, 1)
        with self.assertRaises(ValueError):
            watch([e] * 513)

    def test_stream_does_not_consume_review_before_yielding(self):
        events = simulated("burst")
        lines = [json.dumps(e) + "\n" for e in events]
        source = io.StringIO("".join(lines) + "bad line after the terminal update")
        stream = listen(source)
        self.assertEqual(next(stream)["action"], "ask")
        self.assertEqual(source.tell(), len("".join(lines[:96])))
        self.assertEqual(next(stream)["verdict"], "not_repeated")
        self.assertEqual(list(stream), [])
        self.assertEqual(list(listen(io.StringIO("".join(lines[:95])))), [])
        with self.assertRaises(ValueError):
            list(listen(io.StringIO(" " * 16385)))

    def test_cli_stream_prefix_and_demo_agree(self):
        for name in ("stable", "shift", "burst"):
            events = simulated(name)
            demo = json.loads(call("watch", "--demo", name)[1])
            with patch("sys.stdin", io.StringIO(json.dumps(dict(events=events)))):
                code, output, err = call("watch")
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(json.loads(output), watch(events))
            with patch("sys.stdin", io.StringIO("".join(json.dumps(e) + "\n" for e in events))):
                code, output, err = call("watch", "--stream")
            self.assertEqual((code, err), (0, ""))
            self.assertEqual([json.loads(line) for line in output.splitlines()], demo["updates"])
        for raw in ("[]", "{}", '{"events":[],"target":"x"}', '{"events":[],"events":[]}', " " * 1048577):
            with patch("sys.stdin", io.StringIO(raw)):
                self.assertEqual(call("watch")[0], 2)

    def test_offline_bundle_contains_exact_replays_and_script_digest(self):
        html = build_watch.build()
        script, = re.findall(r"<script>(.*?)</script>", html, re.S)
        digest = b64encode(sha256(script.encode()).digest()).decode()
        self.assertIn(f"script-src 'sha256-{digest}'", html)
        data = build_watch.replay()
        self.assertIn(json.dumps(data), script)
        for name, row in data.items():
            self.assertEqual(row["updates"], watch(simulated(name))["updates"])
            self.assertEqual(len(row["matches"]), 112)
