import unittest

from curious.holdout import check, inspect_table


HEADER = "group,score\n"
TABLE = HEADER + "A,8\nB,0\nB,10\nA,12\nB,11\n"
TEST = {"metric": "score", "left": "A", "right": "B", "relation": "gt"}


class HoldoutTests(unittest.TestCase):
    def test_schema_hides_values_and_group_counts(self):
        schema = {"columns": ["score"], "groups": ["A", "B"], "rows": 5}
        self.assertEqual(inspect_table(TABLE), schema)
        self.assertEqual(inspect_table(HEADER + "B,5\nB,6\nA,7\nA,8\nA,9"), schema)

    def test_reordered_columns_quotes_unicode_bom_and_blank_lines(self):
        text = ('\ufeff\r\n time, group,得分\r\n 30,乙, 1 \r\n20,乙,3\r\n'
                '\r\n 40,"甲,一",0\r\n50,"甲,一",2')
        self.assertEqual(inspect_table(text), {
            "columns": ["time", "得分"], "groups": ["乙", "甲,一"], "rows": 4,
        })
        test = {**TEST, "metric": "得分", "left": "乙", "right": "甲,一"}
        self.assertEqual(check(text, test)["status"], "measured")
        self.assertEqual(check(text, {**test, "metric": "time"})["status"], "counterexample")

    def test_unequal_group_sizes_and_unused_groups(self):
        result = check(TABLE + "C,99\nC,123\n", TEST)
        self.assertEqual(result, check(TABLE, TEST))
        self.assertEqual(set(result), {"status", "evidence", "steps", "counts"})
        self.assertEqual(result["status"], "measured")
        self.assertEqual(result["counts"], {"left": 2, "right": 3})
        self.assertIn("A 10 > B 7", result["evidence"])
        for step in result["steps"]:
            self.assertEqual(set(step), {"label", "detail"})
            self.assertTrue(step["label"] and step["detail"])

    def test_failed_prediction_reports_actual_direction(self):
        result = check(TABLE, {**TEST, "relation": "lt"})
        self.assertEqual(result["status"], "counterexample")
        self.assertIn("A 10 > B 7", result["evidence"])
        self.assertIn("A 10 > B 7", result["steps"][-1]["detail"])
        swapped = check(TABLE, {**TEST, "left": "B", "right": "A"})
        self.assertEqual(swapped["status"], "counterexample")
        self.assertIn("B 7 < A 10", swapped["evidence"])
        self.assertEqual(swapped["counts"], {"left": 3, "right": 2})

    def test_decimal_tie_fails_both_strict_predictions(self):
        text = HEADER + "A,.1\nA,+0.2\nB,0.15\nB,15e-2\n"
        for relation in ("lt", "gt"):
            result = check(text, {**TEST, "relation": relation})
            self.assertEqual(result["status"], "counterexample")
            self.assertIn("A 0.15 = B 0.15", result["evidence"])
            self.assertIn("tie", result["steps"][-1]["detail"])

    def test_near_tie_preserves_sub_float_difference(self):
        text = HEADER + "A,1\nA,1.000000000000000001\nB,1\nB,1\n"
        result = check(text, TEST)
        self.assertEqual(result["status"], "measured")
        self.assertIn("A 1.0000000000000000005 > B 1", result["evidence"])

    def test_negative_and_recurring_means(self):
        text = HEADER + "A,-.75\nA,-25E-2\nB,0\nB,-1\nB,-0.0\n"
        result = check(text, {**TEST, "relation": "lt"})
        self.assertEqual(result["status"], "measured")
        self.assertIn("A -0.5 < B -1/3", result["evidence"])

    def test_invalid_test(self):
        for bad in [
            None, [], TEST.keys(), {}, {**TEST, "extra": 1}, {**TEST, "metric": "group"},
            {**TEST, "metric": "Score"}, {**TEST, "left": "C"}, {**TEST, "right": "C"},
            {**TEST, "left": "B"}, {**TEST, "relation": "ge"}, {**TEST, "relation": ">"},
            *({**TEST, key: []} for key in TEST),
            *({k: v for k, v in TEST.items() if k != key} for key in TEST),
        ]:
            with self.subTest(test=bad), self.assertRaises(ValueError):
                check(TABLE, bad)

    def test_bad_rows_and_headers(self):
        for bad in [
            None, b"", "", HEADER, HEADER + "A,1\nA,2\n", TABLE + "C,1\n",
            "group\nA\nA\nB\nB\n", TABLE.replace("group", "label"),
            TABLE.replace("score", "group"), TABLE.replace("score", " "),
            TABLE.replace("score", "score, score "), TABLE.replace("score", "x" * 81),
            TABLE + "A,0,1\n", TABLE + "A\n", TABLE + " ,0\n", TABLE + "A, \n",
            TABLE + '"A,0', TABLE + '"A\nB",1\n', TABLE + "A\x00,0\n",
            TABLE + "A" * 81 + ",1\n", TABLE + "A,0\n" * 10_000,
            TABLE + "".join(f"{i},1\n{i},2\n" for i in range(63)),
            "group," + ",".join(f"x{i}" for i in range(17)) + "\n",
            TABLE + "字" * 350_000,
        ]:
            with self.subTest(prefix=str(bad)[:50]), self.assertRaises(ValueError):
                inspect_table(bad)

    def test_numeric_limits(self):
        for bad in [
            "NaN", "Infinity", "-inf", "1/2", "0x10", "1_000", "1e", ".", "１２",
            "1e-19", "1e19", "1e" + "9" * 5000, "1" * 31, "0." + "1" * 19, ".8e-18",
        ]:
            with self.subTest(value=bad[:50]), self.assertRaises(ValueError):
                inspect_table(TABLE + f"A,{bad}\n")
        self.assertEqual(inspect_table(TABLE + "A," + "1" * 30 + "e18\nB,1e-18\n")["rows"], 7)

    def test_invalid_unused_metric_does_not_leak_value(self):
        text = "group,score,other\nA,0,1\nA,1,2\nB,2,3\nB,3,PRIVATE-VALUE"
        for validate in (inspect_table, lambda data: check(data, TEST)):
            with self.assertRaises(ValueError) as exc:
                validate(text)
            self.assertNotIn("PRIVATE-VALUE", str(exc.exception))
