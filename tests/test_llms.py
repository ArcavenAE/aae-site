"""Tests for the Guides block of public/llms.txt, which scripts/sync-marvel-reference.py writes.

The script runs from a copy in a scratch site tree against a one-command
marvel reference, so no real file is written. Standard library only.

Run: python3 -m unittest discover -s tests -v
"""

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_home import sidebar_titles

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "sync-marvel-reference.py"
LLMS = ROOT / "public" / "llms.txt"
SHA = "a" * 40


def guides(text):
    block = text.split("## Guides", 1)[1].split("\n## ", 1)[0]
    return re.findall(r"^- \[[^\]]+\]\((/[a-z0-9-]+/)\)", block, re.MULTILINE)


def titles(text):
    """The title of each page listed by its own address, the command reference excepted, by slug."""
    return {slug: title for title, slug in re.findall(r"^- \[([^\]]+)\]\(/([a-z0-9-]+)/\)", text, re.MULTILINE)}


class GeneratedLlms(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        site = self.tmp / "site"
        (site / "scripts").mkdir(parents=True)
        shutil.copy(SCRIPT, site / "scripts" / SCRIPT.name)
        marvel = self.tmp / "marvel"
        (marvel / "docs" / "reference").mkdir(parents=True)
        (marvel / "docs" / "reference" / "marvel.md").write_text("## marvel\n\nAgent orchestration control plane\n")
        env = {"PATH": "/usr/bin:/bin", "HOME": str(self.tmp), "TMPDIR": str(self.tmp),
               "GIT_CEILING_DIRECTORIES": str(self.tmp), "MARVEL_COMMIT": SHA}
        r = subprocess.run([sys.executable, "-I", str(site / "scripts" / SCRIPT.name), str(marvel)],
                           env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, f"the reference sync must run: {r.stderr}")
        self.text = (site / "public" / "llms.txt").read_text()

    def test_the_guides_list_the_guides_in_order(self):
        self.assertEqual(guides(self.text), ["/e1-tour/", "/m3-tour/", "/c3-tour/", "/c1-tour/", "/e2-tour/", "/harnesses/"])

    def test_the_titles_are_the_sidebar_titles(self):
        found = titles(self.text)
        self.assertEqual(len(found), 6)
        self.assertEqual(found, {slug: sidebar_titles().get(slug) for slug in found})

    def test_each_tour_line_says_what_the_page_shows(self):
        for stem in ("m3-tour", "c3-tour"):
            with self.subTest(page=stem):
                lines = [l for l in self.text.splitlines() if f"(/{stem}/)" in l]
                self.assertEqual(len(lines), 1, f"the guides must list /{stem}/ once")
                self.assertRegex(lines[0], r"\): \S")


class CommittedLlms(unittest.TestCase):
    def test_the_committed_file_lists_the_guides_in_order(self):
        self.assertEqual(guides(LLMS.read_text()), ["/e1-tour/", "/m3-tour/", "/c3-tour/", "/c1-tour/", "/e2-tour/", "/harnesses/"])

    def test_the_titles_are_the_sidebar_titles(self):
        found = titles(LLMS.read_text())
        self.assertGreater(len(found), 6)
        self.assertEqual(found, {slug: sidebar_titles().get(slug) for slug in found})

    def test_the_listed_tours_have_pages(self):
        for link in guides(LLMS.read_text()):
            with self.subTest(link=link):
                self.assertTrue((ROOT / "src" / "content" / "docs" / f"{link.strip('/')}.md").exists())


if __name__ == "__main__":
    unittest.main()
