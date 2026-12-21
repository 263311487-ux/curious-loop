from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from curious import engine, interests, wander


class TestCrossNotes(TestCase):
    def test_example_produces_one_traceable_unverified_analogy(self):
        notes = {name: engine.read(Path("examples", name))
                 for name in ("studio.md", "greenhouse.md", "pilot.md")}
        row, = wander.across(notes)
        self.assertNotIn("id", row)
        self.assertEqual((row["kind"], row["status"]), ("connection", "open"))
        self.assertEqual(row["source"], "greenhouse.md:3")
        self.assertIn("feedback delay", row["question"])
        self.assertIn("untested", row["evidence"])
        self.assertIn("Opposite", row["next"])
        self.assertEqual(interests.topics(row), ["feedback"])
        for step, name in zip(row["steps"], ("greenhouse.md", "studio.md")):
            self.assertIn(name, row["question"])
            self.assertEqual(step["label"], name + ":3")
            self.assertIn(notes[name].splitlines()[2], step["detail"])

    def test_moving_lines_and_reordering_do_not_reopen_a_receipt(self):
        a, b = "湿度传感器的反馈延迟增加。 #园艺", "调节反馈延迟会改变回声。 #Audio"
        first = wander.across({"录音.md": b, "灌溉.md": a})
        self.assertIn("反馈延迟", first[0]["question"])
        self.assertEqual(interests.topics(first[0]), ["audio", "园艺"])
        with TemporaryDirectory() as directory:
            book = engine.Notebook(Path(directory))
            saved, = engine.select(first, 1, book)
            moved = wander.across({"灌溉.md": "\n\n" + a, "录音.md": "\n" + b})
            self.assertEqual(engine.identify(moved[0]), saved["id"])
            self.assertEqual(engine.select(moved, 1, book), [])
            self.assertEqual(book.load(), ([saved], []))
            changed = wander.across({"灌溉.md": a.replace("增加", "缩短"), "录音.md": b})
            self.assertNotEqual(engine.identify(changed[0]), saved["id"])

    def test_marked_terms_outweigh_long_unmarked_terms_and_repeated_mentions(self):
        docs = {"a": "Calibration drift.\nWind alters `Drift`.",
                "b": "Calibration of `drift` affects rainfall."}
        row, = wander.across(docs)
        self.assertIn("drift", row["question"])
        self.assertEqual(row["source"], "a:2")

    def test_a_phrase_marked_only_in_the_second_note(self):
        docs = {"a": "Soil feedback delay.", "b": "Studio `Feedback Delay`."}
        row, = wander.across(docs)
        self.assertIn("feedback delay", row["question"])
        self.assertIn("feedback delay", wander.across({**docs, "c": "Feedback delayed."})[0]["question"])

    def test_common_terms_and_identical_sentences_are_silent(self):
        for docs in [
            {"a": "A cooldown slows.", "b": "A cooldown grows.", "c": "Track cooldown."},
            {"a": "Soil `feedback delay`", "b": "Studio `feedback delay`", "c": "Air feedback delay"},
            {"a": "室内。延迟增加。", "b": "延迟增加。室外。"},
            {"a": "- Delays rise. Wind falls.", "b": "Rain stops. `Delays` rise! #climate"},
            {"a": "Audio #feedback", "b": "Plants #feedback"},
        ]:
            with self.subTest(notes=docs):
                self.assertEqual(wander.across(docs), [])

    def test_ignore_navigation_fences_and_completed_tasks(self):
        for text in [
            "# cooldown", "```txt\n`cooldown` grows.\n```", "~~~\ncooldown ends.\n~~~",
            "- [x] increase cooldown", "  + [X] cooldown", "[x] cooldown",
            "[cooldown](jump.md)", "![badge](cooldown.svg)", "[cooldown][ref]",
            "[cooldown]: ./target", "https://site.org/cooldown", "<img alt='cooldown'>",
        ]:
            with self.subTest(text=text):
                self.assertEqual(wander.across({"a": text, "b": "Observe cooldown."}), [])

    def test_one_per_pair_then_global_limit(self):
        docs = {"a": "Warmth cooldown frost.", "b": "Overload warmth cooldown.",
                "c": "Night frost overload."}
        rows = wander.across(docs)
        self.assertEqual(len(rows), 3)
        self.assertEqual(wander.across(dict(reversed(docs.items()))), rows)
        self.assertEqual(wander.across(docs, limit=2), rows[:2])
        self.assertEqual(wander.across(docs, limit=0), [])

    def test_input_bounds(self):
        for value in [None, {}, {"a": "note"}, {str(n): "" for n in range(13)},
                      {"a": None, "b": ""}, {"a": "字" * 349525, "b": "xx"},
                      {"a": "", "A": ""}, {"a": "", " ": ""}, {"a": "", "../b": ""},
                      {"a": "", "b\n": ""}, {"a": "", "C:\\b.md": ""}]:
            with self.assertRaises(ValueError):
                wander.across(value)
        for limit in [-1, None, 1.0, True]:
            with self.assertRaises(ValueError):
                wander.across({"a": "", "b": ""}, limit)

    def test_continue_counting_known_terms_when_index_fills(self):
        filler = " ".join(f"item{i}" for i in range(66000))
        docs = {"a": "Wind cooldown", "b": "Thermal cooldown", "c": filler + " cooldown"}
        self.assertEqual(wander.across(docs), [])
