"""Tests for the home page's links to the two tour pages.

Needs the Python standard library only.

Run: python3 -m unittest discover -s tests -v
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = ROOT / "src" / "content" / "docs" / "index.mdx"
DOCS = ROOT / "src" / "content" / "docs"


def hero_links():
    text = HOME.read_text()
    front = text.split("\n---\n", 1)[0]
    return re.findall(r"^\s+link: (\S+)$", front, re.MULTILINE)


class HomePage(unittest.TestCase):
    def test_the_hero_links_the_e1_tour(self):
        self.assertIn("/e1-tour/", hero_links())

    def test_the_hero_links_the_m3_tour(self):
        self.assertIn("/m3-tour/", hero_links(), "the home page must link the M3 tour like the E1 one")

    def test_the_m3_link_follows_the_e1_link(self):
        links = hero_links()
        self.assertIn("/m3-tour/", links)
        self.assertEqual(links.index("/m3-tour/"), links.index("/e1-tour/") + 1)

    def test_the_hero_links_the_c3_tour_after_the_m3_one(self):
        links = hero_links()
        self.assertIn("/c3-tour/", links, "the home page must link the C3 tour")
        self.assertEqual(links.index("/c3-tour/"), links.index("/m3-tour/") + 1)

    def test_every_hero_tour_link_has_a_page(self):
        for link in hero_links():
            if link.endswith("-tour/"):
                with self.subTest(link=link):
                    self.assertTrue((DOCS / f"{link.strip('/')}.md").exists())

    def test_the_intro_counts_the_three_step_through_pages(self):
        body = HOME.read_text().split("\n---\n", 1)[1]
        self.assertNotIn("two step-through pages", body)
        self.assertIn("three step-through pages", body)


if __name__ == "__main__":
    unittest.main()
