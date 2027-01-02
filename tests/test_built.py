"""Checks that the build wrote a page for every docs page.

This test needs dist/, which only `npm run build` makes, so the Site workflow
runs it in its own step after the build, and the earlier discover step leaves it
out: load_tests below returns nothing under discovery and loads the tests when
the file is named. It fails, and never skips, when dist/ is absent: a check that skips on a
missing build passes on the one run where nothing was built.

Run after a build: python3 -m unittest tests/test_built.py -v
"""

import gzip
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "src" / "content" / "docs"
DIST = ROOT / "dist"
ADDRESSES = ROOT / "tests" / "fixtures" / "addresses.txt"


def switched_on():
    """Door two is on once its page is no longer a draft. Every check of it follows this."""
    front = (DOCS / "keep-working.mdx").read_text().split("\n---\n", 1)[0]
    return "draft: true" not in front.splitlines()


def search_index():
    """The text of the search index's page records, which the build writes gzipped."""
    return [gzip.decompress(p.read_bytes()) for p in sorted(DIST.glob("pagefind/fragment/*.pf_fragment"))]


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


    def test_every_address_the_site_had_still_answers(self):
        """The list was taken from main before the front page was rebuilt. A page that moves needs a redirect first."""
        had = [l for l in ADDRESSES.read_text().splitlines() if l and not l.startswith("#")]
        self.assertGreater(len(had), 100, "the address list is cut short")
        gone = [a for a in had if not (DIST / a.strip("/") / ("index.html" if a.endswith("/") else "")).is_file()]
        self.assertEqual(gone, [], f"addresses that no longer answer: {gone}")

    def test_old_section_links_on_the_browse_page_still_land(self):
        """The page had other headings before its guides were grouped under the three ideas."""
        page = (DIST / "what-else" / "index.html").read_text()
        old = ("start-here", "stories", "running-a-team-of-agents", "agents-that-talk-to-each-other-director")
        self.assertEqual({i: page.count(f'id="{i}"') for i in old}, dict.fromkeys(old, 1))


class BuiltFrontPage(unittest.TestCase):
    """The published build carries door two only once it is switched on."""

    def front(self):
        self.assertTrue((DIST / "index.html").is_file(), "dist/index.html is absent: run npm run build first")
        return (DIST / "index.html").read_text()

    def test_door_one_is_on_the_front_page(self):
        self.assertIn("See every agent on one screen", self.front())

    def test_the_door_two_page_is_built_and_listed_only_when_switched_on(self):
        on = switched_on()
        self.assertEqual((DIST / "keep-working" / "index.html").is_file(), on)
        listed = any("/keep-working/" in p.read_text() for p in DIST.glob("sitemap*.xml"))
        self.assertEqual(listed, on)
        self.assertEqual("/keep-working/" in self.front(), on)

    def test_door_two_is_on_the_front_page_only_when_switched_on(self):
        page = self.front()
        self.assertEqual("Hit your limit" in page, switched_on())
        self.assertEqual("your own subscription is used up" in page, switched_on())

    def test_search_holds_door_two_only_when_switched_on(self):
        records = search_index()
        # The control: the records are readable, and hold a page that is published.
        self.assertTrue(any(b'"url":"/one-screen/"' in r for r in records), "no search record for /one-screen/")
        self.assertEqual(any(b'"url":"/keep-working/"' in r for r in records), switched_on())


if __name__ == "__main__":
    unittest.main()
