"""Keep the offline catalog tied to the public, self-contained Pages demos."""

from html.parser import HTMLParser
from pathlib import Path
import unittest

from curious import __version__
from curious.lab_export import render
from tools import (build_discover, build_explore, build_gap, build_goals, build_home, build_learning,
                   build_progress, build_resume, build_scripts, build_trail, build_watch, build_wonder)


class Catalog(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.resources = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and "download" in attrs:
            self.links.append((attrs.get("id"), attrs.get("href"), attrs["download"]))
        if tag in ("base", "script", "link", "iframe", "object") or "src" in attrs:
            self.resources.append(tag)


class DownloadsPage(unittest.TestCase):
    def setUp(self):
        self.page = Path("downloads.html").read_text(encoding="utf8")
        self.catalog = Catalog()
        self.catalog.feed(self.page)
        self.catalog.close()

    def test_same_origin_links_match_public_filenames_and_anchors(self):
        expected = ["discover", "resume", "progress", "goals", "trail", "gap", "watch", "learning", "wonder",
                    "explore", "scripts", "note", "paired", "pulse", "lab", "connect", "bridge", "seek"]
        self.assertEqual(self.catalog.links, [
            (name, "index.html" if name == "note" else f"{name}.html", f"curious-loop-{name}.html")
            for name in expected
        ])
        self.assertIn(f"{len(expected)} demos", self.page)
        self.assertIn(f"{len(expected)} 个演示", self.page)
        self.assertIn(f"/releases/tag/v{__version__}", self.page)
        self.assertEqual(self.catalog.resources, [])
        self.assertIn("default-src 'none'", self.page)

    def test_linked_demos_embed_their_scripts(self):
        pages = {
            "discover.html": build_discover.build(),
            "resume.html": build_resume.build(),
            "progress.html": build_progress.build(),
            "goals.html": build_goals.build(),
            "trail.html": build_trail.build(),
            "gap.html": build_gap.build(),
            "watch.html": build_watch.build(),
            "learning.html": build_learning.build(),
            "wonder.html": build_wonder.build(),
            "explore.html": build_explore.build(),
            "index.html": build_home.build(),
            "scripts.html": build_scripts.build(),
            "pulse.html": Path("pulse.html").read_text(encoding="utf8"),
        }
        for name, path, _ in self.catalog.links:
            with self.subTest(name=name):
                html = pages[path] if path in pages else render(name)
                self.assertIn("<script>", html)
                self.assertNotIn("<script src=", html)
