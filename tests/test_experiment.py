import unittest

from curious.experiment import discover

HEADER = "variant,group,successes,trials\n"
ROWS = "A,easy,81,90\nA,hard,2,10\nB,easy,10,10\nB,hard,27,90\n"


def probe(rows):
    return discover(HEADER + rows, "example.csv")


class ExperimentTests(unittest.TestCase):
    def test_reversal(self):
        result, = probe(ROWS)
        self.assertEqual(set(result), {
            "counts",
            "kind", "question", "observation", "prediction", "evidence",
            "next", "source", "status", "steps",
        })
        self.assertEqual(result["kind"], "reversal")
        self.assertEqual(result["source"], "example.csv")
        self.assertEqual(result["status"], "counterexample")
        self.assertIn("A 83% > B 37%", result["observation"])
        self.assertIn("B 65% > A 55%", result["evidence"])
        self.assertEqual(len(result["steps"]), 3)
        self.assertIn("B 100% > A 90%", result["steps"][1]["detail"])
        self.assertIn("B 30% > A 20%", result["steps"][1]["detail"])

    def test_order_bom_and_newlines(self):
        text = "\ufeffgroup, trials,variant, successes\r\n\r\n"
        text += "hard,90,B,27\r\neasy,10,B,10\r\nhard,10,A,2\r\neasy,90,A,81"
        self.assertEqual(discover(text, "example.csv"), probe(ROWS))

    def test_multiple_rivals(self):
        findings = probe(ROWS + "C,easy,10,10\nC,hard,35,90\n")
        self.assertEqual(len(findings), 2)
        self.assertIn("B wins", findings[0]["evidence"])
        self.assertIn("C wins", findings[1]["evidence"])

    def test_only_overall_winner_is_evaluated(self):
        self.assertEqual(probe(ROWS + "C,easy,1,1\nC,hard,1,1\n"), [])

    def test_no_unique_winner(self):
        self.assertEqual(probe(ROWS + "C,other,83,100\n"), [])

    def test_no_strict_reversal(self):
        for table in [
            ROWS.replace("27,90", "18,90"),
            ROWS.replace("27,90", "10,90"),
            "A,x,1,1\n",
            "A,x,1,10\nA,y,90,90\nB,x,2,10\n",
            "A,x,1,10\nA,y,2,10\nA,z,100,100\nB,x,2,10\nB,y,3,10\n",
        ]:
            with self.subTest(table=table):
                self.assertEqual(probe(table), [])

    def test_partial_overlap_uses_shared_groups(self):
        finding, = probe(ROWS + "A,exclusive,100,100\n")
        self.assertIn("83%", finding["observation"])
        self.assertNotIn("exclusive", finding["steps"][1]["detail"])

    def test_rounding_cannot_create_false_tie(self):
        finding, = probe(ROWS.replace("27,90", "200001,1000000"))
        self.assertIn("less than 0.01", finding["steps"][1]["detail"])

    def test_bad_input(self):
        for text in [
            "", HEADER, "variant,group,group,trials\nA,x,1,1",
            HEADER + "A,x,1,1,foo", HEADER + "A,x,2", HEADER + ROWS * 2,
            HEADER + "A,,1,1", HEADER + "A,x,0,0", HEADER + "A,x,2,1",
            HEADER + "A,x,-1,3", HEADER + "A,x,1,2.0", HEADER + "A,x,1,1e3",
            HEADER + "A,x,1,9999999999999", HEADER + 'A,"x,1,2',
            HEADER + "x" * 81 + ",x,1,1", HEADER + "x" * 1048576,
            HEADER + "".join(f"{i},x,0,1\n" for i in range(33)),
            HEADER + "".join(f"x,{i},0,1\n" for i in range(65)),
        ]:
            with self.subTest(text=text[:80]):
                with self.assertRaises(ValueError):
                    discover(text, "example.csv")
