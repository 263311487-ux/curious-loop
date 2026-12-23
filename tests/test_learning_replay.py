from unittest import TestCase
from unittest.mock import patch

from tools import replay_learning as replay


class LearningReplay(TestCase):
    def test_shared_schedule_uses_each_task_at_most_once(self):
        groups, answers = replay.load()
        rounds = replay.schedule(groups, 7)
        self.assertEqual(rounds, replay.schedule(groups, 7))
        self.assertEqual(len(answers), 500)
        self.assertEqual(len(rounds), 10)
        keys = []
        for episodes in rounds:
            topics = {ep.candidate.topic for ep in episodes}
            self.assertEqual(len(topics), len(episodes))
            self.assertGreaterEqual(len(topics), 2)
            for ep in episodes:
                tasks = ep.warmup + [ep.candidate] + ep.feedback + ep.test
                self.assertEqual({x.topic for x in tasks}, {ep.candidate.topic})
                keys.extend(x.key for x in tasks)
        self.assertEqual(len(keys), 294)
        self.assertEqual(len(set(keys)), len(keys))

    def test_only_selected_checks_and_completed_feedback_reach_later_rounds(self):
        groups, answers = replay.load()
        rounds = replay.schedule(groups, 0)[:3]
        choices = [{"action": "check", "index": 1}, {"action": "stop"}, {"action": "stop"}]
        with patch.object(replay.drive, "decide", side_effect=choices) as decide:
            result = replay.run(rounds, answers, "adaptive")
        self.assertEqual(result["queries"], 1)
        selected = rounds[0][1]
        for t, call in enumerate(decide.call_args_list, 1):
            history, candidates = call.args
            self.assertEqual(len(history), 2 * len(rounds[t - 1]))
            self.assertTrue(all(set(c) == {"topic", "context", "cost"} for c in candidates))
            self.assertEqual(call.kwargs["budget"], 0.04)
            experience = call.kwargs["experience"]
            self.assertEqual(experience["round"], t)
            if t == 1:
                self.assertEqual(experience["lessons"], [])
                continue
            lesson, = experience["lessons"]
            self.assertEqual(lesson["round"], 1)
            self.assertEqual(lesson["check_id"], selected.candidate.key)
            self.assertEqual([s["id"] for s in lesson["samples"]], [x.key for x in selected.feedback])

    def test_changing_test_labels_cannot_change_decisions_or_feedback(self):
        groups, answers = replay.load()
        rounds = replay.schedule(groups, 3)
        changed = answers.copy()
        for episodes in rounds:
            for ep in episodes:
                for task in ep.test:
                    changed[task.key] = not answers[task.key]
        with patch.object(replay.drive, "decide", wraps=replay.drive.decide) as decide:
            original = replay.run(rounds, answers, "adaptive")
            calls = decide.call_args_list.copy()
            decide.reset_mock()
            altered = replay.run(rounds, changed, "adaptive")
            self.assertEqual(calls, decide.call_args_list)
        self.assertEqual(original["actions"], altered["actions"])
        self.assertNotEqual(original["brier"], altered["brier"])

    def test_paired_comparisons_count_every_split(self):
        report = replay.evaluate(2)
        self.assertEqual(report["per_split"]["test"], 84)
        self.assertEqual(report["means"]["passive"]["queries"], 0)
        for row in report["means"].values():
            self.assertTrue(0 <= row["brier"] <= 1)
            self.assertLessEqual(row["queries"], 10)
        for counts in [*report["versus_passive"].values(), report["adaptive_versus_drive"]]:
            self.assertEqual(sum(counts.values()), 2)
