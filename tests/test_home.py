"""Tests for the home page: its links resolve, every sidebar page is linked, and the first-slice note is gone.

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


def hero_links():
    text = HOME.read_text()
    front = text.split("\n---\n", 1)[0]
    return re.findall(r"^\s+link: (\S+)$", front, re.MULTILINE)


PUBLIC = ROOT / "public"
HOME_GROUPS = ("Start here", "Stories", "Use cases", "director")


def home_text():
    return HOME.read_text()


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


class HomePage(unittest.TestCase):
    def test_home_links_resolve(self):
        """Every home link is a page that exists, and every page in the sidebar groups is linked, the reference excepted."""
        links = home_links()
        self.assertTrue(links, "the home page has no links")
        empty = [label for label in HOME_GROUPS if not sidebar_group(label)]
        self.assertEqual(empty, [], "sidebar groups that are absent or empty, so nothing is held to a link: " + ", ".join(empty))
        broken = unresolved_links(links)
        missing = unlinked_pages(links, HOME_GROUPS)
        self.assertEqual(broken, [], "home links that name no page: " + ", ".join(broken))
        self.assertEqual(missing, [], "pages in a sidebar group that the home page does not link: " + ", ".join(missing))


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

    def test_the_home_body_does_not_call_the_site_a_first_slice(self):
        body = HOME.read_text().split("\n---\n", 1)[1]
        self.assertNotIn("This site is a first slice", body)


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
