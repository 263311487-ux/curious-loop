from unittest import TestCase
from unittest.mock import patch

from tools import evaluate_learning as bench


class LearningEvaluation(TestCase):
    def test_symmetric_choices_and_disjoint_batches(self):
        tasks = bench.sample(7, "swap", 8)
        self.assertEqual(tasks, bench.sample(7, "swap", 8))
        self.assertEqual([t.useful for t in tasks], [tasks[0].useful] * 4 + [tasks[-1].useful] * 4)
        self.assertNotEqual(tasks[0].useful, tasks[-1].useful)
        for task in tasks:
            for topic in bench.TOPICS:
                contexts = [tuple(row["context"].values()) for row in bench.history()
                            if row["topic"] == topic]
                self.assertTrue(all(x[0] == x[1] for x in contexts))
                unseen = [bench.CHECK] + [x for x, _ in task.feedback[topic] + task.test[topic]]
                self.assertTrue(all(x[0] != x[1] for x in unseen))
                self.assertEqual(len(set(unseen)), 1 + bench.FEEDBACK + bench.TEST)
        offers = [dict(topic=k, context=bench.context(bench.CHECK), cost=bench.COST) for k in bench.TOPICS]
        for order in (offers, offers[::-1]):
            self.assertEqual(bench.drive.decide(bench.history(), order, budget=bench.COST)["index"], 0)

    def test_only_chosen_feedback_reaches_later_decisions(self):
        tasks = bench.sample(5, "stable", 4)
        actions = [dict(action="check", index=1)] + [dict(action="stop")] * 3
        with patch.object(bench.drive, "decide", side_effect=actions) as choose:
            result = bench.run(tasks, "adaptive")
        self.assertEqual(result["queries"], 1)
        first = tasks[0]
        topic = first.order[1]
        before, after = bench.forecasts(), bench.forecasts(topic, first.answers[topic])
        samples = [dict(id=f"s1_{i}", before=before[topic, x], after=after[topic, x], outcome=y)
                   for i, (x, y) in enumerate(first.feedback[topic], 1)]
        lesson = dict(round=1, topic=topic, check_id="c1", samples=samples)
        for t, call in enumerate(choose.call_args_list, 1):
            self.assertEqual(call.args[0], bench.history())
            self.assertEqual(call.args[1], [dict(topic=k, context=bench.context(bench.CHECK), cost=bench.COST)
                                            for k in tasks[t - 1].order])
            self.assertEqual(call.kwargs, dict(budget=bench.COST,
                                               experience=dict(round=t, lessons=[] if t == 1 else [lesson])))
        # Changing all test outcomes cannot change a single selector input.
        flipped = [task._replace(test={k: [(x, not y) for x, y in rows]
                                       for k, rows in task.test.items()}) for task in tasks]
        with patch.object(bench.drive, "decide", side_effect=actions) as replay:
            different = bench.run(flipped, "adaptive")
        self.assertEqual(replay.call_args_list, choose.call_args_list)
        self.assertNotEqual(result["brier"], different["brier"])

    def test_shuffling_changes_only_credit_for_a_fixed_sequence_of_queries(self):
        tasks = bench.sample(23, "swap", 68)
        with patch.object(bench.drive, "decide", return_value=dict(action="check", index=0)) as choose:
            direct = bench.run(tasks, "adaptive")
            self.assertEqual(bench.run(tasks, "shuffled"), direct)
        calls = [call.kwargs["experience"] for call in choose.call_args_list]
        self.assertEqual(len(calls[-1]["lessons"]), 64)
        self.assertTrue(any(t.flip_credit for t in tasks[:-1]))
        for i, task in enumerate(tasks[:-1], 1):
            original = calls[i]["lessons"][-1]
            shuffled = calls[len(tasks) + i]["lessons"][-1]
            self.assertEqual(original["topic"], task.order[0])
            self.assertEqual(shuffled, original | dict(topic=task.order[int(task.flip_credit)]))

    def test_controls_and_budget(self):
        report = bench.evaluate(2, 4)
        for scenario, means in report["means"].items():
            self.assertIsNone(means["passive"]["useful_per_query"])
            self.assertEqual(means["passive"]["queries"], 0)
            self.assertEqual(means["drive"]["queries"], 4)
            self.assertEqual(means["drive"]["brier_reduction_vs_drive"], 0)
            for row in means.values():
                self.assertLessEqual(row["queries"], 4)
                self.assertAlmostEqual(row["queries"] * bench.COST, row["spent"])
                if scenario == "noise_only":
                    self.assertEqual(row["useful_per_round_by_quarter"], [0] * 4)
