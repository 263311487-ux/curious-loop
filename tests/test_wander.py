import unittest

from curious.wander import discover


TEXT = """## Queue
A longer cooldown keeps bursts apart.
## Other
No data here.
## Greenhouse
Roots need a cooldown after heat stress."""


def visit(text):
    return discover(text, "notes.md")


class WanderTests(unittest.TestCase):
    def test_evidence_is_traceable(self):
        result, = visit(TEXT)
        self.assertEqual(visit(TEXT), [result])
        self.assertEqual(result["kind"], "connection")
        self.assertEqual(result["status"], "open")
        self.assertEqual(result["source"], "notes.md:2")
        self.assertIn("cooldown", result["question"])
        self.assertIn("Queue", result["question"])
        self.assertIn("Greenhouse", result["question"])
        self.assertIn("untested", result["evidence"])
        self.assertIn("Opposite", result["next"])
        for step, line in zip(result["steps"], [2, 6]):
            self.assertEqual(step["label"], f"notes.md:{line}")
            self.assertIn(TEXT.splitlines()[line - 1], step["detail"])

    def test_chinese_shared_term(self):
        text = "# 灌溉\n湿度传感器的反馈延迟增加。\n# 天气\n# 音频\n调节反馈延迟会改变回声。"
        result, = visit(text)
        self.assertIn("反馈延迟", result["question"])
        self.assertIn("湿度", result["steps"][0]["detail"])

    def test_marked_priority_case_insensitive(self):
        text = "# Soil\nMeasuring \x60Cache\x60 efficiency.\n# Cloud\n# Storage\nCheck \x60cache\x60 efficiency."
        result, = visit(text)
        self.assertIn("cache", result["question"])

    def test_ignore_empty_repeated_or_adjacent(self):
        for text in [
            "", "no headings", "cooldown\n# A\n# B\ncooldown",
            "# Here\ncooldown spikes\n# There\ncooldown drops",
            TEXT.replace("Greenhouse", "Queue"),
            TEXT.replace("No data here.", "Another cooldown example"),
            TEXT.replace("Roots need a cooldown after heat stress.", TEXT.splitlines()[1]),
            "# First\nWhat about this example?\n# Second\n# Last\nWhat about this?",
        ]:
            with self.subTest(text=text):
                self.assertEqual(visit(text), [])

    def test_skip_fences(self):
        block = "~~~sh\n# Commands\necho cooldown\n~~~"
        result, = visit(TEXT.replace("No data here.", block))
        self.assertEqual(result["steps"][1]["label"], "notes.md:9")
        self.assertEqual(visit(TEXT.replace("A longer cooldown keeps bursts apart.", block)), [])

    def test_long_line_snippet_near_match(self):
        finding, = visit(TEXT.replace("A longer", "x" * 9000))
        detail = finding["steps"][0]["detail"]
        self.assertIn("cooldown", detail)
        self.assertLess(len(detail), 150)

    def test_skip_navigation(self):
        page = "# Top\n[Research](docs/research.md)\n# Other\n# End\nRead [research](docs/research.md)."
        self.assertEqual(visit(page), [])

    def test_bounds(self):
        for value in ["x" * 1048577, "字" * 350000, None]:
            with self.assertRaises(ValueError):
                visit(value)
