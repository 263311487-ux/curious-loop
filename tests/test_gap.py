"""Questions should depend on the history alone and survive an honest check."""

from copy import deepcopy
from hashlib import sha256
from base64 import b64encode
import io
import json
import re
from unittest import TestCase
from unittest.mock import patch

from curious import drive
from curious.gap import demo, gap, pair_predictor
from test_cli import call


def builds(n=16):
    return [dict(id=f"run{i}", conditions=dict(cache=x, batch=x), results=dict(fast=x))
            for i in range(n) for x in [bool(i % 2)]]


class GapTests(TestCase):
    def test_invents_one_unseen_single_change_and_two_opposing_forecasts(self):
        history = builds()
        saved = deepcopy(history)
        ask = gap(history)
        self.assertEqual(ask["action"], "propose")
        self.assertEqual(ask["target"], "fast")
        self.assertEqual(ask["conditions"], dict(batch=False, cache=True))
        self.assertEqual(ask["p_true"], 0.5)
        self.assertGreater(ask["gain_bits"], 0.7)
        self.assertEqual([r["rule"] for r in ask["contrast"]], ["cache", "batch"])
        self.assertEqual([r["p_true"] for r in ask["contrast"]], [0.95, 0.05])
        self.assertEqual([r["matches"] for r in ask["contrast"]], [[16, 16]] * 2)
        self.assertNotIn(ask["conditions"], [r["conditions"] for r in history])
        changed = [k for k in ask["conditions"] if ask["conditions"][k] != ask["anchor"][k]]
        self.assertEqual(changed, [ask["changed"]])
        self.assertIn(ask["anchor"], [r["conditions"] for r in history])
        self.assertEqual(saved, history)
        for row in history:
            row["conditions"] = dict(reversed(list(row["conditions"].items())))
        self.assertEqual(gap(history), ask)

    def test_inverse_rules_and_target_are_selected_from_history(self):
        history = builds(32)
        for i, row in enumerate(history):
            x = bool(i % 2)
            row["conditions"] = dict(blue=x, small=not x, unused=i % 4 < 2, fixed=True)
            row["results"] = dict(static=i % 8 < 4, green=x)
        answer = gap(history)
        self.assertEqual(answer["target"], "green")
        self.assertEqual({c["rule"] for c in answer["contrast"]}, {"blue", "not small"})
        self.assertEqual(answer["conditions"]["blue"], answer["conditions"]["small"])
        self.assertTrue(answer["conditions"]["fixed"])
        self.assertIn(answer["changed"], ("blue", "small"))

    def test_too_little_data_constant_noise_or_a_single_rule_give_no_experiment(self):
        for n in (0, 1, 15):
            self.assertEqual(gap(builds(n))["reason"], "short_history")
        for mode in ("constant", "noise", "one", "rare"):
            history = builds(32)
            for i, r in enumerate(history):
                if mode == "constant":
                    r["results"]["fast"] = True
                elif mode == "noise":
                    r["results"]["fast"] = i % 4 < 2
                elif mode == "rare":
                    r["conditions"] = dict(batch=i < 2, cache=i < 2)
                    r["results"]["fast"] = i < 2
                else:
                    r["conditions"]["batch"] = i % 4 < 2
                    r["conditions"]["other"] = i % 8 < 4
                    r["conditions"]["fixed"] = True
            self.assertEqual(gap(history)["action"], "stop", mode)

    def test_all_history_excludes_previously_seen_combinations_even_outside_fit(self):
        older = [dict(id=f"other{i}", conditions=dict(batch=x, cache=not x), results=dict(fast=x))
                 for i, x in enumerate([False, True])]
        self.assertEqual(gap(older + builds(64))["reason"], "covered")
        result = gap(older[:1] + builds(64))
        self.assertEqual(result["conditions"], older[1]["conditions"])
        self.assertEqual(result["contrast"][0]["matches"], [64, 64])

    def test_demo_exposes_opposite_futures_but_no_future_value_enters_the_question(self):
        d = demo()
        self.assertTrue(d["simulated"])
        self.assertEqual(d["ask"], gap(builds()))
        for name, value in [("fast", True), ("slow", False)]:
            out = d["outcomes"][name]
            self.assertEqual(out["before"], 0.5)
            self.assertEqual(out["conditions"], dict(cache=False, batch=True))
            observations = [dict(topic="fast", context=r["conditions"], outcome=r["results"]["fast"])
                            for r in builds()]
            observations.append(dict(topic="fast", context=d["ask"]["conditions"], outcome=value))
            self.assertAlmostEqual(out["p_true"], drive.predict(observations, "fast", out["conditions"]))
        self.assertLess(d["outcomes"]["fast"]["p_true"], 0.1)
        self.assertGreater(d["outcomes"]["slow"]["p_true"], 0.9)
        self.assertEqual(d["outcomes"]["slow"]["balanced"], 0.5)
        self.assertEqual(d["outcomes"]["fast"]["balanced"], 0.5)

    def test_four_rules_leave_the_other_direction_open_after_either_observation(self):
        records = builds()
        proposal = gap(records)
        other = dict(cache=False, batch=True)
        self.assertEqual(proposal["sensitivity"], dict(conditions=other, seen=0,
                                                       before=0.5, if_true=0.5, if_false=0.5))
        for value in (False, True):
            check = dict(id="fresh", conditions=proposal["conditions"], results=dict(fast=value))
            predict = pair_predictor(records + [check], proposal)
            self.assertAlmostEqual(predict(other), 0.5)
            self.assertAlmostEqual(predict(check["conditions"]), 0.905 if value else 0.095)
            self.assertAlmostEqual(predict(dict(cache=True, batch=True)), 0.95)
            self.assertAlmostEqual(predict(dict(cache=False, batch=False)), 0.05)
            with self.assertRaises(ValueError):
                predict(dict(cache=1, batch=False))
            with self.assertRaises(ValueError):
                predict(dict(cache=True))
        with self.assertRaises(ValueError):
            pair_predictor(records, dict(proposal, target="missing"))
        with self.assertRaises(ValueError):
            pair_predictor(records, dict(proposal, contrast=[proposal["contrast"][0]] * 2))

    def test_interaction_model_can_learn_that_both_conditions_are_needed(self):
        history = builds()
        proposal = gap(history)
        for cache in (True, False):
            history.append(dict(id=f"probe_{cache}", conditions=dict(cache=cache, batch=not cache),
                                results=dict(fast=False)))
        predict = pair_predictor(history, proposal)
        self.assertAlmostEqual(predict(dict(cache=False, batch=True)), 0.095)
        self.assertAlmostEqual(predict(dict(cache=True, batch=False)), 0.095)
        self.assertEqual(gap(history)["reason"], "covered")

    def test_many_results_do_not_promote_a_chance_match_in_short_histories(self):
        from tools.evaluate_gap import short_noise
        sample = short_noise(87)
        self.assertEqual(sum(r["conditions"]["a"] != r["results"]["y5"] for r in sample), 15)
        self.assertEqual(gap(sample)["action"], "stop")
        for r in sample:
            r["results"]["y5"] = not r["conditions"]["a"]
        ask = gap(sample)
        self.assertEqual(ask["action"], "propose")
        self.assertTrue(all(c["adjusted_p"] <= 0.05 for c in ask["contrast"]))

    def test_counterfactuals_use_the_same_window_even_if_the_oldest_row_expires(self):
        history = builds(64)
        for i, r in enumerate(history):
            r["conditions"]["other"] = i % 4 < 2
        for i in range(2):
            history[i]["conditions"] = dict(batch=True, cache=False, other=bool(i))
        check = gap(history)["sensitivity"]
        self.assertEqual(check["before"], check["if_true"])
        self.assertEqual(check["before"], check["if_false"])
        self.assertNotEqual(check["before"], 0.5)

    def test_csv_example_waits_for_selection_before_running_one_check(self):
        from examples import gap as csv_example
        with patch.object(csv_example, "observe", wraps=csv_example.observe) as writer:
            stream = csv_example.run()
            proposal = next(stream)
            self.assertEqual(writer.call_count, 16)
            self.assertEqual(proposal["target"], "quoted")
            outcome = next(stream)
            self.assertEqual(writer.call_count, 17)
            self.assertEqual(outcome["observed"]["conditions"], proposal["conditions"])
            self.assertTrue(outcome["observed"]["results"]["quoted"])
            self.assertEqual(outcome["p_true"], 0.5)
            self.assertEqual(list(stream), [])

    def test_verified_progress_redirects_or_suppresses_a_topic_without_creating_a_gap(self):
        lessons = [dict(round=i, topic="fast", check_id=f"check{i}",
                        samples=[dict(id=f"later{i}", before=0.5, after=0.1, outcome=True)])
                   for i in (1, 2)]
        history = builds()
        experience = dict(round=3, lessons=lessons)
        self.assertEqual(gap(history, experience=experience)["reason"], "no_progress")
        self.assertEqual(gap(history, experience=dict(round=10, lessons=lessons))["action"], "propose")
        for r in history:
            r["results"]["ready"] = r["results"]["fast"]
        self.assertEqual(gap(history)["target"], "fast")
        self.assertEqual(gap(history, experience=experience)["target"], "ready")
        with self.assertRaises(ValueError):
            gap([], experience=dict(round=1, lessons=lessons))

    def test_strict_record_validation_including_short_inputs(self):
        r = builds()[0]
        for invalid in (None, {}, [None], [r, r], [r] * 513, [dict(r, target="fast")],
                        [dict(r, id="bad id")], [dict(r, conditions={})], [dict(r, results={})],
                        [dict(r, results=dict(cache=True))], [dict(r, results={"bad name": True})],
                        [dict(r, conditions=dict(x=1))], [dict(r, results=dict(fast="true"))],
                        [dict(r, results={f"k{i}": False for i in range(9)})],
                        [r, dict(r, id="second", conditions=dict(other=True))],
                        [r, dict(r, id="second", results=dict(other=True))]):
            with self.assertRaises(ValueError):
                gap(invalid)

    def test_largest_schema_and_batch_are_bounded(self):
        records = []
        for i in range(512):
            x = bool(i % 2)
            records.append(dict(id=f"r{i}", conditions={f"c{j}": x for j in range(8)},
                                results={f"y{j}": x for j in range(8)}))
        result = gap(records)
        self.assertEqual(result["action"], "propose")
        self.assertEqual(len(result["conditions"]), 8)

    def test_stdin_contract_and_no_made_up_inputs(self):
        with patch("sys.stdin", io.StringIO(json.dumps(dict(records=builds())))):
            code, out, err = call("gap")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(json.loads(out), gap(builds()))
        self.assertEqual(json.loads(call("gap", "--demo")[1]), demo())
        for raw in ("[]", '{"records":[],"target":"x"}', '{"records":[],"candidates":[]}',
                    '{"records":[],"experience":null}', '{"records":[],"records":[]}', " " * 1048577):
            with patch("sys.stdin", io.StringIO(raw)):
                self.assertEqual(call("gap")[0], 2)

    def test_replay_embeds_the_hashed_inline_script_with_the_cli_results(self):
        from tools import build_gap
        html = build_gap.build()
        script, = re.findall(r"<script>(.*?)</script>", html, re.S)
        digest = b64encode(sha256(script.encode()).digest()).decode()
        self.assertIn(f"script-src 'sha256-{digest}'", html)
        self.assertIn(json.dumps(demo()), script)
