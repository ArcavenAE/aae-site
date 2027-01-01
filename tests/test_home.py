"""Tests for the front page and for /what-else/, which holds the list the front page used to carry.

Needs the Python standard library only.

Run: python3 -m unittest discover -s tests -v
"""

import re
import unittest
from pathlib import Path

from test_pages import sidebar_group

ROOT = Path(__file__).resolve().parent.parent
HOME = ROOT / "src" / "content" / "docs" / "index.mdx"
DOCS = ROOT / "src" / "content" / "docs"
WHAT_ELSE = DOCS / "what-else.md"
DOORS = ROOT / "src" / "components" / "Doors.astro"


PUBLIC = ROOT / "public"
HOME_GROUPS = ("Start here", "Stories", "Use cases", "director")


def home_text():
    return HOME.read_text()


def what_else_text():
    return WHAT_ELSE.read_text() if WHAT_ELSE.is_file() else ""


def front_page_text():
    """The front page's own words: its MDX and the door cards it draws."""
    return home_text() + (DOORS.read_text() if DOORS.is_file() else "")


def home_links(text=None):
    """Every site link on the home page, from the hero actions and the body: /slug/ and /file paths."""
    text = home_text() if text is None else text
    front, _, body = text.partition("\n---\n")
    found = re.findall(r"^\s+link: (\S+)$", front, re.MULTILINE)
    found += re.findall(r"\]\((/[^)#\s]*)", body)
    return found


def link_resolves(link):
    """True when a site link names a docs page, a reference page or a file under public/."""
    path = link.strip("/")
    if not path:
        return True
    if any((DOCS / f"{path}{ext}").is_file() for ext in (".md", ".mdx")):
        return True
    return (PUBLIC / path).is_file()


def unresolved_links(links):
    return sorted({l for l in links if not link_resolves(l)})


def unlinked_pages(links, groups):
    """The pages of the named sidebar groups that no link names, as /slug/ paths."""
    linked = {l.strip("/") for l in links}
    missing = []
    for label in groups:
        for slug in sidebar_group(label) or []:
            if slug not in linked and not slug.startswith("reference/"):
                missing.append(f"/{slug}/")
    return missing


class WhatElsePage(unittest.TestCase):
    def test_the_list_links_resolve_and_cover_the_sidebar(self):
        """Every link is a page that exists, and every page in the sidebar groups is linked, the reference excepted."""
        links = home_links(what_else_text())
        self.assertTrue(links, "/what-else/ is absent or has no links")
        empty = [label for label in HOME_GROUPS if not sidebar_group(label)]
        self.assertEqual(empty, [], "sidebar groups that are absent or empty, so nothing is held to a link: " + ", ".join(empty))
        broken = unresolved_links(links)
        missing = unlinked_pages(links, HOME_GROUPS)
        self.assertEqual(broken, [], "links that name no page: " + ", ".join(broken))
        self.assertEqual(missing, [], "pages in a sidebar group that /what-else/ does not link: " + ", ".join(missing))

    def test_the_tours_keep_their_order(self):
        links = home_links(what_else_text())
        for slug in ("/e1-tour/", "/m3-tour/", "/c3-tour/"):
            self.assertIn(slug, links)
        self.assertEqual(links.index("/m3-tour/"), links.index("/e1-tour/") + 1)
        self.assertEqual(links.index("/c3-tour/"), links.index("/m3-tour/") + 1)


class FrontPage(unittest.TestCase):
    def test_the_headline_and_the_line_under_it(self):
        text = home_text()
        self.assertIn("Bring your own tools.", text)
        self.assertIn("If it runs in a terminal, Marvel runs it.", text)

    def test_the_two_doors(self):
        text = front_page_text()
        for words in (
            "See every agent on one screen, and spot the frozen ones.",
            "Start your next agent through Marvel and it's on the list.",
            "Hit your limit, keep working.",
            "Marvel doesn't move the stopped agent's work for you.",
        ):
            with self.subTest(words=words):
                self.assertIn(words, text)

    def test_door_two_is_off_unless_the_build_switches_it_on(self):
        self.assertTrue(DOORS.is_file(), "the door cards component is absent")
        source = DOORS.read_text()
        self.assertIn("import.meta.env.PUBLIC_DOOR_TWO === 'on'", source)
        self.assertRegex(source, r"\{doorTwo && \(")

    def test_every_link_resolves_and_the_rest_of_the_site_is_one_away(self):
        links = home_links()
        self.assertIn("/what-else/", links)
        self.assertEqual(unresolved_links(links), [])

    def test_no_word_the_reader_has_not_met_yet(self):
        text = front_page_text()
        self.assertTrue(DOORS.is_file(), "the door cards component is absent")
        found = re.findall(r"\b(manifests?|seats?|workspaces?|clusters?|coming soon)\b", text, re.IGNORECASE)
        self.assertEqual(found, [])


class HomeParsing(unittest.TestCase):
    TEXT = "---\nhero:\n  actions:\n    - text: a\n      link: /e1-tour/\n---\n\n- [x](/handoff/)\n- [y](/llms.txt)\n- [z](https://example.org/a/)\n"

    def test_links_come_from_the_hero_and_the_body_and_not_from_other_hosts(self):
        self.assertEqual(home_links(self.TEXT), ["/e1-tour/", "/handoff/", "/llms.txt"])

    def test_a_link_to_no_page_is_found(self):
        self.assertEqual(unresolved_links(["/e1-tour/", "/no-such-page/"]), ["/no-such-page/"])

    def test_a_public_file_and_a_reference_page_resolve(self):
        self.assertEqual(unresolved_links(["/llms.txt", "/reference/marvel/"]), [])

    def test_a_group_page_the_home_does_not_link_is_found(self):
        missing = unlinked_pages(["/e1-tour/"], ("Use cases",))
        self.assertIn("/recover-a-lost-fleet/", missing)

    def test_a_sidebar_label_that_is_not_there_has_no_group(self):
        self.assertFalse(sidebar_group("No such group"))

    def test_a_group_page_the_home_links_is_not_missing(self):
        self.assertNotIn("/recover-a-lost-fleet/", unlinked_pages(["/recover-a-lost-fleet/"], ("Use cases",)))


if __name__ == "__main__":
    unittest.main()
