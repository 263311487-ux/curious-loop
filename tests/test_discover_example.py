"""Bound the local host's work and measure only untouched number strings."""

from copy import deepcopy
from unittest import TestCase
from unittest.mock import Mock

from curious.discover import discover, predict
from examples.discover import CHECKS, case, explore, prepare, run


class NumberChecks(TestCase):
    def test_only_verified_training_results_are_visible(self):
        records, pool = prepare()
        self.assertEqual(len(pool), 16)
        self.assertEqual(len(records), 40)
        self.assertEqual(len({case(i)[0] for i in range(56)}), 56)
        for i, row in enumerate(records):
            text, original = case(i)
            flags = row["conditions"]
            self.assertEqual(flags["ascii_digits"], text.isascii())
            self.assertEqual(flags["underscore"], "_" in text)
            if i < 24:
                self.assertNotIn(row["id"], pool)
                self.assertEqual(row["results"], dict(ascii_match=text.isascii(), parses=True))
            else:
                self.assertEqual(pool[row["id"]], text)
                self.assertEqual(row, original)
                self.assertEqual(row["results"], dict.fromkeys(CHECKS))
        self.assertFalse(CHECKS["parses"]("not_a_number"))

    def test_each_callback_is_only_for_the_requested_cell(self):
        records, pool = prepare()
        original = deepcopy(records)
        answers = []

        def check(key, target):
            expected = discover(records, budget=2, answers=answers)
            self.assertEqual((key, target), (expected["id"], expected["target"]))
            value = CHECKS[target](pool[key])
            answers.append(dict(id=key, target=target, value=value))
            return value

        result = explore(records, check)
        self.assertEqual(result, discover(records, budget=2, answers=answers))
        self.assertEqual(records, original)
        self.assertEqual(len(answers), 2)
        self.assertEqual(len({(r["id"], r["target"]) for r in answers}), 2)
        self.assertEqual(result["reason"], "budget")
        callback = Mock()
        self.assertEqual(explore(records[:24], callback)["action"], "stop")
        callback.assert_not_called()

    def test_recompute_brier_on_separate_numbers(self):
        result = run()
        records, pool = prepare()
        by_id = {r["id"]: r["results"] for r in records}

        def score():
            errors = []
            for i in range(40, 56):
                text, row = case(i)
                self.assertNotIn(text, pool.values())
                for name, check in CHECKS.items():
                    p = predict(records, name, row["conditions"])
                    errors.append((p - check(text)) ** 2)
            return sum(errors) / 32

        self.assertEqual(result["test_strings"], 16)
        self.assertAlmostEqual(result["brier"]["before"], score())
        for a in result["trace"]:
            self.assertEqual(a["input"], pool[a["id"]])
            self.assertEqual(a["value"], CHECKS[a["target"]](a["input"]))
            by_id[a["id"]][a["target"]] = a["value"]
        self.assertAlmostEqual(result["brier"]["after"], score())
