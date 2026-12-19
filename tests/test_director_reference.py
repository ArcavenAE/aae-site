"""Tests for the director shim page and the command list, which scripts/sync-director-reference.py writes.

The record names the director commit the page was read at, and the list the
page checks read must hold commands. The script also runs from a copy in a
scratch site tree against a small director reference, so no real file is
written. Standard library only.

Run: python3 -m unittest discover -s tests -v
"""

import importlib.util
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "sync-director-reference.py"
SHA = "b" * 40

REFERENCE = """# director-mcp shim reference

Intro.

## Command line

| Invocation | Behaviour |
|---|---|
| `director-mcp unread [--json]` | read-only report |
| `director-mcp --preflight` | connect and exit |

## The eight tools

### `send_message`

Sends.

## Addresses and subjects

### `not_a_tool`
"""


def script_module():
    """The sync script as a module, so a test reads names() from it. Fails, not errors, when absent."""
    if not SCRIPT.is_file():
        raise AssertionError(f"{SCRIPT.relative_to(ROOT)} is absent")
    spec = importlib.util.spec_from_file_location("sync_director_reference", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def unlisted(page_text, listed):
    """Each subcommand and tool the page shows that the list does not hold."""
    subs, tools = script_module().names(page_text)
    return sorted((set(subs) | set(tools)) - set(listed))


def read(path):
    assert_file = path.is_file()
    if not assert_file:
        raise AssertionError(f"{path.relative_to(ROOT)} is absent: scripts/sync-director-reference.py writes it")
    return path.read_text()


def entries(path):
    out = []
    for line in read(path).splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            out.append(line)
    return out


class CommittedRecord(unittest.TestCase):
    def test_director_reference_source(self):
        text = read(ROOT / "director-reference-source.txt")
        self.assertRegex(text, r"(?m)^repository: ArcavenAE/director$")
        self.assertRegex(text, r"(?m)^commit: [0-9a-f]{40}$")
        self.assertRegex(text, r"(?m)^path: docs/shim-reference\.md$")

    def test_the_command_list_is_not_empty(self):
        names = entries(ROOT / "director-commands.txt")
        self.assertTrue(names, "director-commands.txt lists no command or tool")
        for expected in ("unread", "send_message", "wait_for_message"):
            self.assertIn(expected, names)

    def test_every_command_and_tool_the_page_shows_is_in_the_list(self):
        page = read(ROOT / "src" / "content" / "docs" / "director-shim.md")
        listed = entries(ROOT / "director-commands.txt")
        self.assertEqual(unlisted(page, listed), [], "the page shows commands the list does not hold")

    def test_the_check_notices_a_dropped_subcommand(self):
        page = read(ROOT / "src" / "content" / "docs" / "director-shim.md")
        listed = [n for n in entries(ROOT / "director-commands.txt") if n != "look"]
        self.assertEqual(unlisted(page, listed), ["look"])

    def test_the_list_holds_nothing_the_page_does_not_show(self):
        page = read(ROOT / "src" / "content" / "docs" / "director-shim.md")
        subs, tools = script_module().names(page)
        self.assertEqual(sorted(entries(ROOT / "director-commands.txt")), sorted(set(subs) | set(tools)))

    def test_the_shim_page_names_the_recorded_commit(self):
        sha = re.search(r"(?m)^commit: ([0-9a-f]{40})$", read(ROOT / "director-reference-source.txt")).group(1)
        page = read(ROOT / "src" / "content" / "docs" / "director-shim.md")
        self.assertIn(f"`docs/shim-reference.md`, at commit `{sha}`", page)


class Script(unittest.TestCase):
    def setUp(self):
        if not SCRIPT.is_file():
            self.fail(f"{SCRIPT.relative_to(ROOT)} is absent")
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.site = self.tmp / "site"
        (self.site / "scripts").mkdir(parents=True)
        (self.site / "src" / "content" / "docs").mkdir(parents=True)
        shutil.copy(SCRIPT, self.site / "scripts" / SCRIPT.name)
        self.director = self.tmp / "director"
        (self.director / "docs").mkdir(parents=True)

    def run_script(self, reference):
        (self.director / "docs" / "shim-reference.md").write_text(reference)
        env = {"PATH": "/usr/bin:/bin", "HOME": str(self.tmp), "TMPDIR": str(self.tmp),
               "GIT_CEILING_DIRECTORIES": str(self.tmp), "DIRECTOR_COMMIT": SHA}
        return subprocess.run([sys.executable, "-I", str(self.site / "scripts" / SCRIPT.name), str(self.director)],
                              env=env, capture_output=True, text=True, timeout=30)

    def test_the_list_holds_the_subcommands_and_the_tools_only(self):
        r = self.run_script(REFERENCE)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(entries(self.site / "director-commands.txt"), ["unread", "send_message"])

    def test_the_page_cites_its_source_and_drops_the_title_line(self):
        self.run_script(REFERENCE)
        page = (self.site / "src" / "content" / "docs" / "director-shim.md").read_text()
        self.assertIn(f"Source: ArcavenAE/director, `docs/shim-reference.md`, at commit `{SHA}`.", page)
        self.assertEqual(page.count("# director-mcp shim reference"), 0)
        self.assertIn("## Command line", page)

    def test_the_one_known_pointer_is_reworded(self):
        ref = REFERENCE.replace(
            "Intro.", "The format is in\n`example-repo/docs/design/director-envelope-and-adapter-events.md` section 2."
        )
        r = self.run_script(ref)
        self.assertEqual(r.returncode, 0, r.stderr)
        page = (self.site / "src" / "content" / "docs" / "director-shim.md").read_text()
        self.assertNotIn("example-repo/", page)
        self.assertIn("director's envelope design note section 2.", page)

    def test_any_other_pointer_into_a_repository_is_refused_by_name(self):
        ref = REFERENCE.replace("Intro.", "See `marvel/docs/design/handoff.md` for more.")
        r = self.run_script(ref)
        self.assertNotEqual(r.returncode, 0, "a pointer the script does not know must stop the sync")
        self.assertIn("marvel/docs/design/handoff.md", r.stderr)
        self.assertFalse((self.site / "director-commands.txt").exists())
        self.assertFalse((self.site / "src" / "content" / "docs" / "director-shim.md").exists())

    def test_a_reference_with_no_tools_is_refused_and_writes_nothing(self):
        r = self.run_script("# director-mcp shim reference\n\nNo tools here.\n")
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse((self.site / "director-commands.txt").exists())
        self.assertFalse((self.site / "src" / "content" / "docs" / "director-shim.md").exists())

    def test_a_reference_with_another_title_is_refused(self):
        r = self.run_script("# something else\n")
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
