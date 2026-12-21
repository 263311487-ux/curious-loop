import copy
from html.parser import HTMLParser
import unittest

from curious.journal import render


def receipt(key, question, status="open", **fields):
    return {"id": key, "question": question, "status": status, "source": "notes.md:2", **fields}


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.elements = []

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))


class TestJournal(unittest.TestCase):
    def test_family_order_filter_and_input_preservation(self):
        leads = [
            receipt("b", "Second question", "measured", parent="a",
                    evidence="Matched tasks.", steps=[{"label": "Repeat", "detail": "Check both."}]),
            receipt("c", "Third question", "resolved", parent="b"),
            receipt("a", "First question", "counterexample", manifest="package.json"),
        ]
        reviews = [{"parent": "b", "outcome": "useful", "result": "Revise the claim",
                    "evidence": "Trial 55", "follow_up": "How stable is this?"}]
        initial = copy.deepcopy((leads, reviews))
        page = render(leads, reviews)
        self.assertEqual(initial, (leads, reviews))
        self.assertLess(page.index("First question"), page.index("Second question"))
        self.assertLess(page.index("Second question"), page.index("Third question"))
        self.assertEqual(page.count("<section "), 1)
        self.assertIn('data-tags="counterexample measured resolved reviewed"', page)
        for text in ("#lead-1", "notes.md:2", "package.json", "Revise the claim", "Trial 55",
                     "How stable is this?", "Matched tasks.", "Check both.", "有用"):
            self.assertIn(text, page)

    def test_no_content_can_create_active_elements(self):
        poison = '</script><img src="private"><button onclick="bad()">click</button><script>'
        lead = receipt(poison, poison, poison, parent=poison, source=poison, evidence=poison,
                       observation=poison, steps=[{"label": poison, "detail": poison}])
        page = render([lead], [{"parent": poison, "result": poison, "evidence": poison}])
        parser = Tags()
        parser.feed(page)
        tags = [tag for tag, _ in parser.elements]
        self.assertEqual(tags.count("script"), 1)
        self.assertEqual(tags.count("button"), 1)
        self.assertNotIn("img", tags)
        self.assertNotIn(poison, page)
        self.assertIn("&lt;img", page)
        self.assertIn("default-src 'none'", page)
        self.assertNotIn("https://", page)

    def test_empty_and_dangling(self):
        self.assertIn('id="empty">', render([], []))
        page = render([receipt("x", "Dangling", parent="missing")],
                      [{"parent": "unknown", "result": "Previous report"}])
        self.assertIn("missing", page)
        self.assertIn("Previous report", page)

    def test_cycles_and_long_chains(self):
        leads = [receipt(str(i), f"Question {i}", parent=str((i-1) % 1200)) for i in range(1200)]
        page = render(leads, [])
        self.assertEqual(page.count("<article "), 1200)
        self.assertEqual(page.count("<section "), 1)

    def test_duplicate_ids(self):
        with self.assertRaises(ValueError):
            render([receipt("a", "first"), receipt("a", "second")], [])
