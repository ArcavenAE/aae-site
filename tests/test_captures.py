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
    "manifest-refused": ["marvel work examples/mixed-adapters.toml"],
    "supervises": ["marvel work examples/supervises.toml"],
    "review-team": ["marvel work examples/review-team.toml"],
}

# The captures that run a scratch marvel daemon and not a scratch bus. Each one
# also names the marvel commit its binary was built from, which is a different
# commit from the director commit of the others.
MARVEL_CAPTURES = ["manifest-refused", "supervises", "review-team"]

# auto-shift is drawn from marvel's docs and not captured: the simulator sends a context
# percentage and no token count (cmd/simulator/main.go, internal/api/store.go at marvel
# 6480ccc0), and the shift trigger acts on tokens, so a simulator run cannot show it fire.
NOT_CAPTURED = "auto-shift"
NOT_CAPTURED_MANIFEST = "examples/auto-shift.toml"

# A claude manifest is captured on a scratch copy whose runtime image and command name the
# simulator. scripts/simulator_swap.py is the one place that edit is made.
SWAP = ROOT / "scripts" / "simulator_swap.py"
SWAPPED = {"supervises": "examples/supervises.toml"}
MARVEL_MAIN = "https://github.com/ArcavenAE/marvel/blob/main/"
SWAP_INPUT = """[workspace]
name = "ws1"

[[team]]
name = "ops"

  [[team.role]]
  name = "supervisor"
  replicas = 1
  supervises = ["alpha", "beta"]

    [team.role.runtime]
    image = "claude"
    command = "claude"
    args = ["--model", "haiku"]

[[team]]
name = "alpha"

  [[team.role]]
  name = "architect"
  replicas = 1

    [team.role.runtime]
    image = "claude"
    command = "claude"
"""

# capture name -> regexes the transcript body must match. The command line is what the script
# says it ran; these tie the page to what the run printed.
BODY_EVIDENCE = {
    "relay-refused": [
        (r"not recorded in asks\.jsonl", "the shim's refusal of an ask that is not on record"),
        (r'"outcome":\s*"refused"', "an audit_lookup result that reads refused"),
    ],
    "manifest-refused": [
        (r"runtime pre-flight failed on \d+ role\(s\)", "marvel's pre-flight refusal, which counts the roles it refused"),
    ],
    "supervises": [
        (r"agent\.ws1\.alpha\.role\.architect\.inbox", "the role inbox of a team the supervisor names"),
        (r"agent\.ws1\.beta\.role\.lead\.inbox", "the role inbox of the second team the supervisor names"),
    ],
    "review-team": [
        (r"reviewer", "the reviewer role"),
        (r"architect", "the architect role"),
        (r"supervisor", "the supervisor role"),
    ],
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
    """True when the page holds the transcript body line for line, as committed.

    An empty body is a substring of every page, so it quotes nothing.
    """
    return bool(body.strip()) and body in page_text


def body_problems(name, body):
    """What the body of a named transcript lacks, as sentences. Names with no evidence rule have none."""
    if not body.strip():
        return [f"{name}: the transcript has a header and no body"]
    return [f"{name}: the body has no match for {why}" for pattern, why in BODY_EVIDENCE.get(name, []) if not re.search(pattern, body)]


def refusal_count_problems(body):
    """The refusal prints "failed on N role(s)" and then one entry per missing command. The two must agree.

    The entries are counted over the whole text and not per line: marvel at 6480ccc0 prints them on one line,
    run together by a replacement character, and a build that prints them on separate lines must pass too.
    """
    m = re.search(r"runtime pre-flight failed on (\d+) role\(s\)", body)
    if not m:
        return ["no refusal count to check"]
    listed = len(re.findall(r'team\[\d+=[^\]]+\]\.role\[\d+=[^\]]+\]: command "[^"]+"', body))
    if listed != int(m.group(1)):
        return [f"the refusal counts {m.group(1)} role(s) and lists {listed} missing command(s): every missing binary must be named"]
    return []


def session_rows(body):
    """The lines after "$ marvel get sessions" that are neither its header nor an empty-table notice.

    A row starts with its WORKSPACE column, for example
    "demo  alpha  writer  1  alpha-writer-g1-0  pending". The block ends at the next
    beat ("$" or "#"). None when the body has no such beat.
    """
    lines = body.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("$ marvel get sessions"):
            rows = []
            for after in lines[i + 1 :]:
                if after.startswith(("$", "#")):
                    break
                text = after.strip()
                if not text or re.match(r"^WORKSPACE\b", text) or re.match(r"(?i)^no (sessions|resources)", text) or re.match(r"^exit: \d+$", text):
                    continue
                rows.append(text)
            return rows
    return None


def load_swap():
    """The swap module, or None when scripts/simulator_swap.py is absent."""
    if not SWAP.is_file():
        return None
    import importlib.util

    spec = importlib.util.spec_from_file_location("simulator_swap", SWAP)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def differing_lines(old, new):
    """(old line, new line) for each line that differs, and None when the line counts differ."""
    a, b = old.splitlines(), new.splitlines()
    if len(a) != len(b):
        return None
    return [(x, y) for x, y in zip(a, b) if x != y]


def swap_problems(old, new):
    """What a swapped copy changes beyond the runtime image and command lines, as sentences."""
    pairs = differing_lines(old, new)
    if pairs is None:
        return ["the copy has a different number of lines from the manifest"]
    out = []
    for x, y in pairs:
        keys = {x.split("=", 1)[0].strip(), y.split("=", 1)[0].strip()}
        if len(keys) != 1 or keys.pop() not in {"image", "command"}:
            out.append(f"the copy changes a line that is not an image or command line: {x.strip()!r} to {y.strip()!r}")
    return out


def use_case_pages():
    """The text of every page in the Use cases group, by slug."""
    return {slug: text for slug, text in group_pages().items() if slug in (sidebar_group("Use cases") or [])}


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

    def test_each_transcript_body_holds_the_evidence_its_page_needs(self):
        problems = []
        for name in sorted(EXPECTED):
            path = TRANSCRIPTS / f"{name}.txt"
            if not path.is_file():
                problems.append(f"{name}: no transcripts/{name}.txt")
                continue
            problems += body_problems(name, transcript_parts(path.read_text())[1])
        self.assertEqual(problems, [], "\n".join(problems))

    def test_each_transcript_is_quoted_by_a_page_that_names_its_commit(self):
        pages = group_pages()
        problems = []
        files = sorted(TRANSCRIPTS.glob("*.txt"))
        self.assertTrue(files, "no transcript is committed: a check over nothing is not a pass")
        for path in files:
            head, body = transcript_parts(path.read_text())
            if not body.strip():
                problems.append(f"{path.name}: the transcript has a header and no body")
                continue
            commit = head[2].split(": ", 1)[1] if len(head) > 2 else ""
            quoting = [slug for slug, text in pages.items() if page_quotes(text, body)]
            if not quoting:
                problems.append(f"{path.name}: no page in the Use cases or director group quotes it as committed")
                continue
            if not any(commit in source_citation(pages[s])[1] for s in quoting):
                problems.append(f"{path.name}: the quoting page ({', '.join(quoting)}) does not name commit {commit}")
        self.assertEqual(problems, [], "\n".join(problems))


class MarvelCaptures(unittest.TestCase):
    def test_the_refusal_names_every_missing_binary_it_counts(self):
        path = TRANSCRIPTS / "manifest-refused.txt"
        self.assertTrue(path.is_file(), "no transcripts/manifest-refused.txt")
        problems = refusal_count_problems(transcript_parts(path.read_text())[1])
        self.assertEqual(problems, [], "\n".join(problems))

    def test_the_refusal_page_shows_that_nothing_started(self):
        path = TRANSCRIPTS / "manifest-refused.txt"
        self.assertTrue(path.is_file(), "no transcripts/manifest-refused.txt")
        rows = session_rows(transcript_parts(path.read_text())[1])
        self.assertIsNotNone(rows, "the capture must list sessions with $ marvel get sessions after the refusal")
        self.assertEqual(rows, [], "a session row after the refusal means something started")

    def test_the_workflow_pins_a_public_marvel_commit(self):
        text = WORKFLOW.read_text()
        self.assertIn("ArcavenAE/marvel", text, "capture.yml does not fetch or build marvel")
        self.assertRegex(text, r"marvel_commit=[0-9a-f]{40}\b", "capture.yml must pin the marvel commit as marvel_commit=<40 hex>")

    def test_a_marvel_transcript_names_a_marvel_commit_that_is_not_the_director_one(self):
        problems = []
        for name in MARVEL_CAPTURES:
            path = TRANSCRIPTS / f"{name}.txt"
            if not path.is_file():
                problems.append(f"{name}: no transcripts/{name}.txt")
                continue
            head = transcript_parts(path.read_text())[0]
            commit = head[2].split(": ", 1)[1] if len(head) > 2 else ""
            if commit == "79f537e201afb0413730992c3b883365161db1e3":
                problems.append(f"{name}: the header names the director commit, not the marvel commit its binary was built from")
        self.assertEqual(problems, [], "\n".join(problems))

    def test_each_marvel_transcript_has_a_page_in_the_use_cases_group_that_quotes_it(self):
        pages = {slug: text for slug, text in group_pages().items() if slug in sidebar_group("Use cases")}
        problems = []
        for name in MARVEL_CAPTURES:
            path = TRANSCRIPTS / f"{name}.txt"
            if not path.is_file():
                problems.append(f"{name}: no transcripts/{name}.txt")
                continue
            body = transcript_parts(path.read_text())[1]
            if not any(page_quotes(text, body) for text in pages.values()):
                problems.append(f"{name}: no page in the Use cases group quotes it")
        self.assertEqual(problems, [], "\n".join(problems))


class SimulatorSwap(unittest.TestCase):
    def swapped(self):
        module = load_swap()
        self.assertIsNotNone(module, "no scripts/simulator_swap.py")
        self.assertTrue(hasattr(module, "swap"), "scripts/simulator_swap.py has no swap(text) function")
        return module.swap(SWAP_INPUT)

    def test_the_swap_names_the_simulator_in_every_role(self):
        new = self.swapped()
        self.assertEqual(new.count('image = "simulator"'), 2, "each of the two roles gets the simulator image")
        self.assertNotIn('image = "claude"', new)
        self.assertNotIn('command = "claude"', new)

    def test_the_swap_touches_only_image_and_command_lines(self):
        problems = swap_problems(SWAP_INPUT, self.swapped())
        self.assertEqual(problems, [], "\n".join(problems))

    def test_the_swap_changes_exactly_four_lines_for_two_roles(self):
        pairs = differing_lines(SWAP_INPUT, self.swapped())
        self.assertIsNotNone(pairs)
        self.assertEqual(len(pairs), 4)

    def test_the_swap_keeps_the_supervises_grant_and_the_role_args(self):
        new = self.swapped()
        self.assertIn('supervises = ["alpha", "beta"]', new)
        self.assertIn('args = ["--model", "haiku"]', new)

    def test_each_swapped_page_names_its_manifest_the_lines_it_changed_and_links_the_original(self):
        pages = use_case_pages()
        problems = []
        for name, manifest in sorted(SWAPPED.items()):
            quoting = {slug: t for slug, t in pages.items() if manifest in t}
            if not quoting:
                problems.append(f"{name}: no page in the Use cases group names {manifest}")
                continue
            for slug, text in quoting.items():
                if MARVEL_MAIN + manifest not in text:
                    problems.append(f"{slug}: no link to the original at {MARVEL_MAIN}{manifest}")
                lines = ['image = "claude"', 'image = "simulator"', 'command = "claude"']
                module = load_swap()
                if module is None:
                    problems.append(f"{slug}: no scripts/simulator_swap.py to say what the command became")
                else:
                    lines += sorted({l.strip() for l in module.swap(SWAP_INPUT).splitlines() if l.strip().startswith("command =")})
                for line in lines:
                    if line not in text:
                        problems.append(f"{slug}: does not show the changed line {line}")
        self.assertEqual(problems, [], "\n".join(problems))


class SwapIsWired(unittest.TestCase):
    def test_the_supervises_case_runs_the_swap_on_its_manifest(self):
        text = SCRIPT.read_text()
        m = re.search(r"^capture_supervises\(\)\s*\{(.*?)^\}", text, re.M | re.S)
        self.assertIsNotNone(m, "capture.sh has no capture_supervises function")
        body = m.group(1)
        self.assertIn("simulator_swap.py", body, "the supervises case must edit its copy with scripts/simulator_swap.py")
        self.assertIn("examples/supervises.toml", body, "the supervises case must start from examples/supervises.toml")
        self.assertNotRegex(body, r"sed[^\n]*supervises", "the copy is made by simulator_swap.py, not by sed")

    def test_no_other_case_runs_the_swap(self):
        text = SCRIPT.read_text()
        outside = re.sub(r"^capture_supervises\(\)\s*\{.*?^\}", "", text, flags=re.M | re.S)
        self.assertNotIn("simulator_swap.py", outside.replace("scripts/simulator_swap.py is", ""), "only the supervises case swaps a manifest")
        self.assertTrue(SWAP.is_file(), "no scripts/simulator_swap.py")


class NotCaptured(unittest.TestCase):
    def test_auto_shift_has_a_page_that_says_why_it_was_not_captured_and_no_capture(self):
        pages = {slug: t for slug, t in use_case_pages().items() if NOT_CAPTURED_MANIFEST in t}
        problems = []
        if not pages:
            problems.append(f"no page in the Use cases group names {NOT_CAPTURED_MANIFEST}")
        for slug, text in pages.items():
            if not re.search(r"(?i)not captured|no capture", text):
                problems.append(f"{slug}: does not say the manifest was not captured")
            if "token" not in text.lower():
                problems.append(f"{slug}: does not say why (the simulator sends no token count)")
            if "cmd/simulator/main.go" not in text:
                problems.append(f"{slug}: does not cite cmd/simulator/main.go, where the simulator builds its heartbeat")
            if MARVEL_MAIN + NOT_CAPTURED_MANIFEST not in text:
                problems.append(f"{slug}: no link to the manifest at {MARVEL_MAIN}{NOT_CAPTURED_MANIFEST}")
            paths, commits = source_citation(text)
            if not commits:
                problems.append(f"{slug}: its Source line names no marvel commit")
            if NOT_CAPTURED_MANIFEST not in paths:
                problems.append(f"{slug}: its Source line does not name {NOT_CAPTURED_MANIFEST}")
        if NOT_CAPTURED in script_names(SCRIPT.read_text()):
            problems.append(f"scripts/capture.sh has a case for {NOT_CAPTURED}")
        if NOT_CAPTURED in workflow_choices(WORKFLOW.read_text()):
            problems.append(f"capture.yml offers {NOT_CAPTURED}")
        if (TRANSCRIPTS / f"{NOT_CAPTURED}.txt").exists():
            problems.append(f"transcripts/{NOT_CAPTURED}.txt exists")
        self.assertEqual(problems, [], "\n".join(problems))


class SessionRowParsing(unittest.TestCase):
    HEADER = "WORKSPACE  TEAM  ROLE  REPLICA  NAME  PHASE  HEALTH"
    ROW = "demo       alpha      writer     1    alpha-writer-g1-0       pending  unknown"

    def test_a_real_shaped_row_after_the_header_is_found(self):
        body = f"# after\n$ marvel get sessions\n{self.HEADER}\n{self.ROW}\n\n"
        self.assertEqual(session_rows(body), [self.ROW])

    def test_the_header_alone_has_no_row(self):
        self.assertEqual(session_rows(f"$ marvel get sessions\n{self.HEADER}\nexit: 0\n"), [])

    def test_an_empty_table_notice_is_not_a_row(self):
        self.assertEqual(session_rows("$ marvel get sessions\nNo sessions found\n"), [])

    def test_a_row_after_the_next_beat_is_not_counted(self):
        self.assertEqual(session_rows(f"$ marvel get sessions\n{self.HEADER}\n# later\n{self.ROW}\n"), [])

    def test_a_body_without_the_beat_is_reported_as_none(self):
        self.assertIsNone(session_rows("$ marvel work x\nok\n"))


class SwapParsing(unittest.TestCase):
    def test_a_copy_that_changes_an_args_line_is_found(self):
        new = SWAP_INPUT.replace('args = ["--model", "haiku"]', 'args = []')
        self.assertEqual(len(swap_problems(SWAP_INPUT, new)), 1)

    def test_a_copy_that_changes_only_image_and_command_passes(self):
        new = SWAP_INPUT.replace('image = "claude"', 'image = "simulator"').replace('command = "claude"', 'command = "../bin/simulator"')
        self.assertEqual(swap_problems(SWAP_INPUT, new), [])

    def test_a_copy_with_a_line_added_is_found(self):
        self.assertEqual(len(swap_problems(SWAP_INPUT, SWAP_INPUT + "x = 1\n")), 1)

    def test_a_line_that_trades_one_key_for_another_is_found(self):
        new = SWAP_INPUT.replace('image = "claude"', 'command = "claude"', 1)
        self.assertEqual(len(swap_problems(SWAP_INPUT, new)), 1)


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

    def test_an_empty_body_is_quoted_by_no_page(self):
        self.assertFalse(page_quotes("any page at all\n", ""))
        self.assertFalse(page_quotes("any page at all\n", "\n"))

    def test_a_header_only_transcript_has_no_body(self):
        head, body = transcript_parts("# command: c\n# date: 2026-01-01\n# commit: " + "a" * 40 + "\n")
        self.assertEqual(len(head), 3)
        self.assertEqual(body_problems("relay-refused", body), ["relay-refused: the transcript has a header and no body"])

    def test_a_relay_transcript_with_a_right_header_and_no_refusal_in_the_body_is_found(self):
        problems = body_problems("relay-refused", "# beat\n$ x\nok\nshim exit: 0")
        self.assertEqual(len(problems), 2)
        self.assertIn("not on record", problems[0])
        self.assertIn("reads refused", problems[1])

    def test_a_relay_transcript_with_one_of_the_two_is_found(self):
        refusal = 'ask "I-0" is not recorded in asks.jsonl; nothing sent'
        problems = body_problems("relay-refused", refusal)
        self.assertEqual(len(problems), 1)
        self.assertIn("reads refused", problems[0])

    def test_a_relay_transcript_with_both_passes(self):
        body = 'ask "I-0" is not recorded in asks.jsonl; nothing sent\n  "outcome": "refused",\n'
        self.assertEqual(body_problems("relay-refused", body), [])

    def test_a_capture_with_no_evidence_rule_needs_only_a_body(self):
        self.assertEqual(body_problems("two-seats", "# beat\n$ x\nout"), [])

    def test_a_page_that_quotes_only_part_does_not_quote_the_transcript(self):
        self.assertFalse(page_quotes("```text\n# beat\n$ x\n```\n", "# beat\n$ x\nout"))


class RefusalParsing(unittest.TestCase):
    REFUSAL = 'runtime pre-flight failed on 2 role(s):\n  team[0=matrix].role[0=analyst-p]: command "claude": not found\n  team[0=matrix].role[1=builder-p]: command "codex": not found\n'

    def test_a_refusal_that_lists_what_it_counts_passes(self):
        self.assertEqual(refusal_count_problems(self.REFUSAL), [])

    def test_a_refusal_whose_entries_are_joined_by_a_replacement_character_passes(self):
        joined = self.REFUSAL.replace("\n  team", "\ufffd  team").rstrip("\n")
        self.assertEqual(joined.count("\n"), 0)
        self.assertEqual(refusal_count_problems(joined), [])

    def test_a_joined_refusal_that_lists_fewer_than_it_counts_is_found(self):
        joined = self.REFUSAL.replace("\n  team", "\ufffd  team").rstrip("\n")
        short = joined.rsplit("\ufffd", 1)[0]
        self.assertEqual(len(refusal_count_problems(short)), 1)

    def test_a_refusal_that_lists_fewer_than_it_counts_is_found(self):
        short = self.REFUSAL.rsplit("  team[0=matrix].role[1", 1)[0]
        self.assertEqual(len(refusal_count_problems(short)), 1)

    def test_a_body_with_no_refusal_is_found(self):
        self.assertEqual(refusal_count_problems("ok"), ["no refusal count to check"])


if __name__ == "__main__":
    unittest.main()
