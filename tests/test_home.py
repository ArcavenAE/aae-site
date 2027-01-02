"""Tests for the front page, its three ideas, and /what-else/, the one page that lists every guide.

Needs the Python standard library only.

Run: python3 -m unittest discover -s tests -v
"""

import re
import unittest
from pathlib import Path

from test_pages import CONFIG, marvel_prefixes, resolve, sidebar_group, sidebar_slugs

ROOT = Path(__file__).resolve().parent.parent
HOME = ROOT / "src" / "content" / "docs" / "index.mdx"
DOCS = ROOT / "src" / "content" / "docs"
WHAT_ELSE = DOCS / "what-else.md"
IDEAS = ROOT / "src" / "components" / "Ideas.astro"


PUBLIC = ROOT / "public"
# The id of each section on the front page, and the sidebar group that holds the same pages.
IDEA_GROUPS = {
    "see": "See and move between your agents",
    "together": "Run different agents together",
    "own-tools": "Use your own tools",
}
HOME_GROUPS = tuple(IDEA_GROUPS.values())
# In the sidebar and in no group. The door-two page is a draft.
UNGROUPED = {"what-else", "about", "keep-working"}


def home_text():
    return HOME.read_text()


def what_else_text():
    return WHAT_ELSE.read_text() if WHAT_ELSE.is_file() else ""


def front_page_text():
    """Home MDX plus section markup, with section href attributes, frontmatter and styles removed."""
    return home_text() + re.sub(r'href="[^"]*"', "", ideas_markup())


def ideas_markup():
    """The three sections' markup: no frontmatter, no styles."""
    text = IDEAS.read_text() if IDEAS.is_file() else ""
    return text.split("\n---\n", 1)[-1].split("<style>", 1)[0]


def idea_section(name):
    found = re.search(rf'<section class="aae-idea" id="{name}">(.*?)</section>', ideas_markup(), re.S)
    return found.group(1) if found else ""


def idea_pages(name):
    """The pages a section lists as its own, in order."""
    found = re.search(r'<ul class="aae-pages">(.*?)</ul>', idea_section(name), re.S)
    return re.findall(r'href="/([a-z0-9-]+)/"', found.group(1)) if found else []


def what_else_group(label):
    """The pages /what-else/ links under one heading, in order."""
    return re.findall(r"\]\(/([a-z0-9-]+)/\)", what_else_section(label))


def what_else_section(label):
    found = re.search(rf"^## {re.escape(label)}\n(.*?)(?=^## |\Z)", what_else_text(), re.S | re.M)
    return found.group(1) if found else ""


def home_links(text=None):
    """Every site link on the home page, from the hero actions and the body: /slug/ and /file paths."""
    text = home_text() if text is None else text
    front, _, body = text.partition("\n---\n")
    found = re.findall(r"^\s+link: (\S+)$", front, re.MULTILINE)
    found += re.findall(r"\]\((/[^)#\s]*)", body)
    return found


def link_resolves(link):
    """True when a site link names a docs page, a reference page or a file under public/."""
    path = link.split("#", 1)[0].strip("/")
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


def idea_titles():
    """Each guide's title in the front page's own lists, by slug."""
    lists = re.findall(r'<ul class="aae-pages">(.*?)</ul>', ideas_markup(), re.S)
    return {s: title for l in lists for s, title in re.findall(r'<a href="/([a-z0-9-]+)/">([^<]*)</a>', l)}


def sidebar_titles():
    """Each labelled page's title in the sidebar, by slug."""
    found = re.findall(r"""slug:\s*'([^']+)',\s*label:\s*(?:'([^']*)'|"([^"]*)")""", CONFIG.read_text())
    return {s: a or b for s, a, b in found}


def what_else_titles():
    """The link text of each guide on /what-else/, by slug."""
    found = [pair for label in HOME_GROUPS for pair in re.findall(r"\[([^\]\n]*)\]\(/([a-z0-9-]+)/\)", what_else_section(label))]
    return {s: title for title, s in found}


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

    def test_the_browse_page_has_the_sidebar_groups_in_the_sidebar_order(self):
        for label in HOME_GROUPS:
            with self.subTest(group=label):
                self.assertTrue(what_else_group(label), "the heading is absent or links nothing")
                self.assertEqual(what_else_group(label), sidebar_group(label))


class ThreeIdeas(unittest.TestCase):
    def test_the_groups_are_in_one_order_in_all_three_places(self):
        """Each place is read in page order, so a group that moves in one of them fails."""
        headings = re.findall(r"^## (.+)$", what_else_text(), re.M)
        labels = [label for _, label in re.findall(r"""label:\s*(['"])(.*?)\1,\s*items:\s*\[""", CONFIG.read_text())]
        sections = re.findall(r'<section class="aae-idea" id="([^"]+)">', ideas_markup())
        key = {label: name for name, label in IDEA_GROUPS.items()}
        self.assertEqual(
            {
                "what-else": [key[h] for h in headings if h in key],
                "sidebar": [key[l] for l in labels if l in key],
                "front page": sections,
            },
            dict.fromkeys(("what-else", "sidebar", "front page"), list(IDEA_GROUPS)),
        )

    def test_every_guide_is_in_exactly_one_group(self):
        grouped = [slug for label in HOME_GROUPS for slug in sidebar_group(label) or []]
        self.assertEqual(sorted(grouped), sorted(set(grouped)), "a guide is in two groups")
        self.assertEqual(sidebar_slugs() - set(grouped), UNGROUPED)

    def test_each_section_lists_the_pages_of_its_sidebar_group(self):
        for name, label in IDEA_GROUPS.items():
            with self.subTest(section=name):
                self.assertTrue(idea_pages(name), "the section is absent or lists no page")
                self.assertEqual(idea_pages(name), sidebar_group(label))

    def test_each_guide_has_one_title_in_all_three_places(self):
        titles = idea_titles()
        grouped = {slug for label in HOME_GROUPS for slug in sidebar_group(label) or []}
        self.assertEqual(set(titles), grouped)
        sidebar = sidebar_titles()
        self.assertEqual({s: sidebar.get(s) for s in titles}, titles)
        self.assertEqual(what_else_titles(), titles)

    def test_one_screen_leads_the_first_idea(self):
        self.assertEqual(idea_pages("see")[:1], ["one-screen"])
        self.assertIn('src="/recordings/onescreen-real.mp4"', idea_section("see"))

    def test_each_section_has_a_command_that_exists(self):
        for name in IDEA_GROUPS:
            with self.subTest(section=name):
                found = re.search(r'<pre class="aae-command">(.*?)</pre>', idea_section(name), re.S)
                self.assertIsNotNone(found, "no command to try")
                for line in found.group(1).splitlines():
                    words = marvel_prefixes(line)
                    self.assertTrue(words, f"no marvel command in {line!r}")
                    for w in words:
                        self.assertIsNotNone(resolve(w), f"no reference page for marvel {' '.join(w)}")

    def test_every_line_of_works_today_links_a_page(self):
        today = idea_section("together").split("<h3>Works today</h3>", 1)[1].split("</ul>", 1)[0]
        items = re.findall(r"<li>(.*?)</li>", today, re.S)
        self.assertTrue(items)
        self.assertEqual([i for i in items if 'href="/' not in i], [])


class FrontPage(unittest.TestCase):
    def test_the_headline_and_the_line_under_it(self):
        text = home_text()
        self.assertIn("Bring your own tools.", text)
        self.assertIn("If it runs in a terminal, Marvel runs it.", text)

    def test_the_lead_and_door_two_keep_their_words(self):
        text = front_page_text()
        for words in (
            "See every agent on one screen, and move between them.",
            "Start your next agent through Marvel and it's on the list.",
            "Hit your limit, keep working.",
            "Marvel doesn't move the stopped agent's work for you.",
        ):
            with self.subTest(words=words):
                self.assertIn(words, text)

    def test_door_two_is_off_unless_the_build_switches_it_on(self):
        self.assertTrue(IDEAS.is_file(), "the front page sections are absent")
        source = IDEAS.read_text()
        self.assertIn("import.meta.env.PUBLIC_DOOR_TWO === 'on'", source)
        self.assertRegex(source, r"\{doorTwo && \(")

    def test_every_link_resolves_and_the_rest_of_the_site_is_one_away(self):
        links = home_links() + re.findall(r'(?:href|src|poster)="(/[^"]*)"', ideas_markup())
        self.assertIn("/what-else/", links)
        self.assertEqual(unresolved_links(links), [])

    def test_no_word_the_reader_has_not_met_yet(self):
        text = front_page_text()
        self.assertTrue(IDEAS.is_file(), "the front page sections are absent")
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
        missing = unlinked_pages(["/e1-tour/"], ("Use your own tools",))
        self.assertIn("/first-run/", missing)

    def test_a_sidebar_label_that_is_not_there_has_no_group(self):
        self.assertFalse(sidebar_group("No such group"))

    def test_a_group_page_the_home_links_is_not_missing(self):
        self.assertNotIn("/first-run/", unlinked_pages(["/first-run/"], ("Use your own tools",)))


if __name__ == "__main__":
    unittest.main()
