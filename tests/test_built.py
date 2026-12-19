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


if __name__ == "__main__":
    unittest.main()
