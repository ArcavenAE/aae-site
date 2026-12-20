"""Holds the capture cases, the workflow choices, the committed transcripts and the pages that quote them to one another.

A director page is evidence only if its transcript was run, so each capture the
site publishes must have a case in scripts/capture.sh, a choice in
.github/workflows/capture.yml, a committed transcript that starts with the
command it ran, and a page that quotes that transcript as committed and names
the same source commit. These tests read committed files only. Standard
library only.

The capture names a page needs are listed in EXPECTED below, with the words the
transcript's "# command:" line must hold. A check over a missing transcript
fails, so the tests stay red until each capture is committed.

Run: python3 -I -m unittest discover -s tests -v
"""

import re
import tempfile
import unittest
from pathlib import Path

from test_pages import CITED_GROUPS, DOCS, sidebar_group, source_citation

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "capture.sh"
WORKFLOW = ROOT / ".github" / "workflows" / "capture.yml"
TRANSCRIPTS = ROOT / "transcripts"

# capture name -> words its transcript's "# command:" line must hold
EXPECTED = {
    "two-seats": ["--preflight", "send_message", "wait_for_message"],
    "blocked-on-me": ["director-mcp unread --by-role"],
    "ask-outlived": ["director-mcp asks --id"],
    "ask-ledger": ["director-mcp ask-reader --once", "director-mcp asks"],
    "mixed-fleet": ["list_roster"],
    "relay-refused": ["send_message", "ask I-", "audit_lookup"],
}


def script_names(text):
    """The names in the first case block of capture.sh, the one that accepts a name."""
    block = text.split('case "$name" in', 1)[1].split("esac", 1)[0]
    return re.findall(r"^\s+([a-z0-9][a-z0-9-]*)\)", block, re.M)


def workflow_choices(text):
    """The choices of the workflow's name input, in order."""
    lines = text.split("options:", 1)[1].splitlines()[1:]
    out = []
    for line in lines:
        m = re.match(r"^\s*-\s+(\S+)\s*$", line)
        if not m:
            break
        out.append(m.group(1))
    return out


def transcript_parts(text):
    """(header lines, body) of a transcript: three header lines, a blank line, then the rest."""
    head, _, body = text.partition("\n\n")
    return head.splitlines(), body.rstrip("\n")


def page_quotes(page_text, body):
    """True when the page holds the transcript body line for line, as committed."""
    return body in page_text


def group_pages():
    """The text of every page in the cited sidebar groups, by slug."""
    out = {}
    for label in CITED_GROUPS:
        for slug in sidebar_group(label) or []:
            matches = list(DOCS.glob(slug + ".md*"))
            if matches:
                out[slug] = matches[0].read_text()
    return out


class CaptureCases(unittest.TestCase):
    def test_the_script_has_a_case_for_each_expected_capture(self):
        names = set(script_names(SCRIPT.read_text()))
        self.assertEqual(sorted(set(EXPECTED) - names), [], "captures with no case in scripts/capture.sh")

    def test_the_workflow_offers_each_expected_capture(self):
        choices = set(workflow_choices(WORKFLOW.read_text()))
        self.assertEqual(sorted(set(EXPECTED) - choices), [], "captures with no choice in capture.yml")

    def test_the_script_and_the_workflow_name_the_same_captures(self):
        self.assertEqual(
            sorted(script_names(SCRIPT.read_text())),
            sorted(workflow_choices(WORKFLOW.read_text())),
            "a choice with no case fails at dispatch, a case with no choice cannot be dispatched",
        )


class CommittedCaptures(unittest.TestCase):
    def test_each_expected_transcript_exists_and_names_its_command(self):
        problems = []
        for name, words in sorted(EXPECTED.items()):
            path = TRANSCRIPTS / f"{name}.txt"
            if not path.is_file():
                problems.append(f"{name}: no transcripts/{name}.txt")
                continue
            command = transcript_parts(path.read_text())[0][0]
            problems += [f"{name}: the command line does not hold {w!r}" for w in words if w not in command]
        self.assertEqual(problems, [], "\n".join(problems))

    def test_each_transcript_is_quoted_by_a_page_that_names_its_commit(self):
        pages = group_pages()
        problems = []
        files = sorted(TRANSCRIPTS.glob("*.txt"))
        self.assertTrue(files, "no transcript is committed: a check over nothing is not a pass")
        for path in files:
            head, body = transcript_parts(path.read_text())
            commit = head[2].split(": ", 1)[1] if len(head) > 2 else ""
            quoting = [slug for slug, text in pages.items() if page_quotes(text, body)]
            if not quoting:
                problems.append(f"{path.name}: no page in the Use cases or director group quotes it as committed")
                continue
            if not any(commit in source_citation(pages[s])[1] for s in quoting):
                problems.append(f"{path.name}: the quoting page ({', '.join(quoting)}) does not name commit {commit}")
        self.assertEqual(problems, [], "\n".join(problems))


class Parsing(unittest.TestCase):
    """The parsing is part of the gate, so it is checked on its own."""

    SCRIPT = 'case "$name" in\n  two-seats) ;;\n  ask-ledger)\n    x=1\n    ;;\n  *) die "unknown" ;;\nesac\ncase "$later" in\n  other) ;;\nesac\n'

    def test_names_come_from_the_first_case_block_only(self):
        self.assertEqual(script_names(self.SCRIPT), ["two-seats", "ask-ledger"])

    def test_the_wildcard_is_not_a_name(self):
        self.assertNotIn("*", script_names(self.SCRIPT))

    def test_choices_stop_at_the_end_of_the_list(self):
        text = "      name:\n        options:\n          - two-seats\n          - ask-ledger\npermissions:\n  - x\n"
        self.assertEqual(workflow_choices(text), ["two-seats", "ask-ledger"])

    def test_the_header_and_body_split_at_the_first_blank_line(self):
        head, body = transcript_parts("# command: c\n# date: 2026-01-01\n# commit: " + "a" * 40 + "\n\n# beat\n$ x\nout\n\n")
        self.assertEqual(len(head), 3)
        self.assertEqual(body, "# beat\n$ x\nout")

    def test_a_page_that_changes_one_byte_does_not_quote_the_transcript(self):
        body = "# beat\n$ x\nout"
        self.assertTrue(page_quotes("before\n```text\n# beat\n$ x\nout\n```\n", body))
        self.assertFalse(page_quotes("before\n```text\n# beat\n$ x\nOut\n```\n", body))

    def test_a_page_that_quotes_only_part_does_not_quote_the_transcript(self):
        self.assertFalse(page_quotes("```text\n# beat\n$ x\n```\n", "# beat\n$ x\nout"))


if __name__ == "__main__":
    unittest.main()
