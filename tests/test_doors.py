"""Tests for the two door pages and the saved output they show. Standard library only.

Run: python3 -m unittest discover -s tests -v
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "src" / "content" / "docs"
ONE = DOCS / "one-screen.mdx"
TWO = DOCS / "keep-working.mdx"
RECORDINGS = ROOT / "src" / "recordings"


def text(path):
    return path.read_text() if path.is_file() else ""


def switched_on():
    """Door two is on once its page is no longer a draft. Every check of it follows this."""
    return "draft: true" not in text(TWO).split("\n---\n", 1)[0].splitlines()


class DoorOne(unittest.TestCase):
    def test_pain_then_proof_then_command(self):
        page = text(ONE)
        marks = ["You have a dozen terminal windows open", "<Steps", "brew install arcavenae/tap/marvel"]
        at = [page.find(m) for m in marks]
        self.assertNotIn(-1, at, f"missing one of {marks}")
        self.assertEqual(at, sorted(at))

    def test_the_limit_of_the_mark_is_said_beside_the_proof(self):
        page = text(ONE)
        said = page.find("An agent is marked when its file sets a time limit and its tool reports activity. A plain program is not marked.")
        self.assertNotEqual(said, -1)
        self.assertLess(said, page.find("brew install"))


class DoorTwo(unittest.TestCase):
    def test_the_build_step_and_the_page_switch_together(self):
        workflow = text(ROOT / ".github" / "workflows" / "site.yml")
        step = workflow.split("\n      - name: Build\n", 1)[1].split("\n      - ", 1)[0]
        self.assertEqual("PUBLIC_DOOR_TWO: 'on'" in step, switched_on(), "the Build step and the draft line disagree")

    def test_the_sidebar_lists_it_only_when_switched_on(self):
        config = text(ROOT / "astro.config.mjs")
        lines = [l for l in config.splitlines() if "'keep-working'" in l]
        self.assertEqual(len(lines), 1)
        self.assertIn("PUBLIC_DOOR_TWO === 'on'", lines[0])

    def test_llms_does_not_list_it(self):
        self.assertTrue(TWO.is_file(), "the door two page is absent")
        self.assertNotIn("keep-working", text(ROOT / "public" / "llms.txt"))


class SavedOutput(unittest.TestCase):
    def files(self):
        found = sorted(RECORDINGS.glob("*.txt"))
        self.assertTrue(found, "no saved output")
        return found

    def test_no_saved_output_names_the_computer_or_a_cost(self):
        for path in self.files():
            with self.subTest(file=path.name):
                body = path.read_text()
                self.assertNotRegex(body, r"(?m)^host ")
                self.assertNotRegex(body, r"\bCOST\b|\$\d")


class Looks(unittest.TestCase):
    def test_the_heading_style_is_kept_off_the_sidebar_links(self):
        css = text(ROOT / "src" / "styles" / "aae.css")
        self.assertIn(".sidebar-content .group-label .large {", css)
        self.assertNotRegex(css, r"(?m)^\.sidebar-content \.large\b")

    def test_the_pain_line_sits_under_the_title(self):
        ideas = text(ROOT / "src" / "components" / "Ideas.astro")
        for title, pain in (("and move between them.</h2>", "You have a dozen"), ("keep working.</h3>", "It's 2:40")):
            with self.subTest(title=title):
                between = ideas.split(title, 1)[1].split(pain, 1)[0]
                self.assertEqual(between.count("<p"), 1)
        self.assertNotIn("aae-pain", ideas)


if __name__ == "__main__":
    unittest.main()
