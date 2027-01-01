"""Checks that the build wrote a page for every docs page.

This test needs dist/, which only `npm run build` makes, so the Site workflow
runs it in its own step after the build, and the earlier discover step leaves it
out: load_tests below returns nothing under discovery and loads the tests when
the file is named. It fails, and never skips, when dist/ is absent: a check that skips on a
missing build passes on the one run where nothing was built.

Run after a build: python3 -m unittest tests/test_built.py -v
"""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "src" / "content" / "docs"
DIST = ROOT / "dist"


def page_slugs():
    slugs = []
    for path in sorted(DOCS.rglob("*")):
        if path.suffix not in (".md", ".mdx"):
            continue
        if "draft: true" in path.read_text().split("\n---\n", 1)[0].splitlines():
            continue
        rel = path.relative_to(DOCS).with_suffix("").as_posix()
        slugs.append("" if rel == "index" else rel)
    return slugs


def load_tests(loader, standard_tests, pattern):
    """Discovery passes a pattern and gets no tests; naming the file passes none and gets them."""
    if pattern is not None:
        return unittest.TestSuite()
    return standard_tests


class BuiltPages(unittest.TestCase):
    def test_dist_exists(self):
        self.assertTrue(DIST.is_dir(), "dist/ is absent: run npm run build first")

    def test_every_page_built(self):
        self.assertTrue(DIST.is_dir(), "dist/ is absent: run npm run build first")
        missing = [
            (s or "(home)")
            for s in page_slugs()
            if not (DIST / s / "index.html" if s else DIST / "index.html").is_file()
        ]
        self.assertEqual(missing, [], f"pages with no dist/<slug>/index.html: {missing}")


class BuiltFrontPage(unittest.TestCase):
    """The published build must not carry door two until it has run with real accounts."""

    def front(self):
        self.assertTrue((DIST / "index.html").is_file(), "dist/index.html is absent: run npm run build first")
        return (DIST / "index.html").read_text()

    def test_door_one_is_on_the_front_page(self):
        self.assertIn("See every agent on one screen", self.front())

    def test_the_door_two_page_is_not_built_or_listed(self):
        self.assertFalse((DIST / "keep-working").exists())
        listed = [p.name for p in sorted(DIST.glob("sitemap*.xml")) if "keep-working" in p.read_text()]
        self.assertEqual(listed, [])
        self.assertNotIn("keep-working", self.front())

    def test_door_two_is_not_published(self):
        page = self.front()
        self.assertNotIn("Hit your limit", page)
        self.assertNotIn("your own subscription is used up", page)


if __name__ == "__main__":
    unittest.main()
