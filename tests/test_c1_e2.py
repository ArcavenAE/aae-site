"""Tests for the C1 and E2 tour pages: scripts/sync-marvel-c1.py, scripts/sync-marvel-e2.py and the pages they write.

Each script copies the step output of marvel's committed transcript,
docs/media/<tour>.txt, into src/content/docs/<tour>-tour.md, in the shape of
the C3 page. The C1 tour has no marvel command in its steps (it types `mcp`
calls to the director shim), so its steps link no reference page. Nothing here
reaches GitHub or Cloudflare. Needs the Python standard library only.

Run: python3 -m unittest discover -s tests -v
"""

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "src" / "content" / "docs"
MEDIA_SCRIPT = ROOT / "scripts" / "media.sh"
ASTRO_CONFIG = ROOT / "astro.config.mjs"
REFERENCE = DOCS / "reference"

TAG = "alpha-20261201-000000-abcdef0"
COMMIT = "887d3b59" + "0" * 32

C1_TRANSCRIPT = """# alice asks
$ mcp alice send_message '{"to":"agent://demo/bob","workspace":"demo","cold":true,"performative":"REQUEST","text":"Deploy to staging now, or wait for the freeze to lift?"}'
{
  "status": "accepted for delivery"
}
shim exit: 0

# bob is away, and the question waits for him
$ mcp bob inbox_summary '{}' summary
  "summary": {
    "total": 1
  }
shim exit: 0

# bob reads it
$ mcp bob wait_for_message '{"max":1}'
{
  "message": {
    "performative": "REQUEST"
  }
}
shim exit: 0

# bob answers
$ mcp bob send_message '{"to":"agent://demo/alice","workspace":"demo","cold":true,"performative":"INFORM","text":"Wait. The freeze lifts at 14:00."}'
{
  "status": "accepted for delivery"
}
shim exit: 0

# alice reads the answer
$ mcp alice wait_for_message '{"max":1}'
{
  "message": {
    "performative": "INFORM"
  }
}
shim exit: 0
"""

E2_TRANSCRIPT = """# work
$ marvel work examples/e2.toml
workspace/away ready

# sessions, team up
$ marvel get sessions
WORKSPACE  TEAM  ROLE    GEN  AGENT NAME        STATE
away       crew  scribe  1    crew-scribe-g1-0  running

# kill a worker
$ marvel kill away/crew-worker-g1-0
session/away/crew-worker-g1-0 killed

# sessions, worker replaced
$ marvel get sessions
WORKSPACE  TEAM  ROLE    GEN  AGENT NAME        STATE
away       crew  scribe  1    crew-scribe-g1-0  running

# read the scribe
$ marvel capture away/crew-scribe-g1-0

# type into the scribe
$ marvel inject away/crew-scribe-g1-0 'back from lunch' --key Enter
injected 15 bytes and Enter into away/crew-scribe-g1-0

# read the scribe again
$ marvel capture away/crew-scribe-g1-0
back from lunch
back from lunch
"""

BANNED = re.compile(
    r"comprehensive|completely|robust|seamless|cutting-edge|best of breed",
    re.IGNORECASE,
)


def read(path):
    return path.read_text() if path.exists() else ""


FIXTURES = ROOT / "tests" / "fixtures"
NOT_SHOWN = re.compile(r"(?ms)^## What the recording does not show\n\n(?P<text>\S.*?)\n\n## Exit$")


def transcript_blocks(text):
    """One block per beat: the command and its output, without the '# beat' line."""
    return ["\n".join(b.splitlines()[1:]).rstrip("\n") for b in text.split("\n# ")]


def page_blocks(page):
    return re.findall(r"```text\n(.*?)\n```", page, re.DOTALL)


class Spec:
    """What differs between the two tours."""

    name = ""
    transcript = ""
    steps = 0
    commands = ()  # reference stems the steps must link
    absent_reference = ()  # reference stems the page must not link


class C1(Spec):
    name = "c1"
    transcript = C1_TRANSCRIPT
    steps = 5
    commands = ()
    absent_reference = ("marvel_work", "marvel_get")


class E2(Spec):
    name = "e2"
    transcript = E2_TRANSCRIPT
    steps = 7
    commands = ("marvel_work", "marvel_get", "marvel_kill", "marvel_capture", "marvel_inject")
    absent_reference = ()


def make_sync_tests(spec):
    script = ROOT / "scripts" / f"sync-marvel-{spec.name}.py"
    page_file = DOCS / f"{spec.name}-tour.md"
    source = ROOT / f"{spec.name}-source.txt"
    others = {"c1": "e2", "e2": "c1"}[spec.name]

    class Sync(unittest.TestCase):
        """Runs a copy of the script in a scratch site tree, so no real file is written."""

        def setUp(self):
            self.tmp = Path(tempfile.mkdtemp())
            self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
            self.site = self.tmp / "site"
            (self.site / "scripts").mkdir(parents=True)
            (self.site / "src" / "content" / "docs").mkdir(parents=True)
            if script.exists():
                shutil.copy(script, self.site / "scripts" / script.name)
            self.marvel = self.tmp / "marvel"
            (self.marvel / "docs" / "media").mkdir(parents=True)
            self.write_transcript(spec.transcript)

        def write_transcript(self, text):
            (self.marvel / "docs" / "media" / f"{spec.name}.txt").write_text(text)

        def page_path(self):
            return self.site / "src" / "content" / "docs" / f"{spec.name}-tour.md"

        def run_sync(self, *extra, commit=COMMIT):
            env = {"PATH": "/usr/bin:/bin", "HOME": str(self.tmp), "TMPDIR": str(self.tmp),
                   "GIT_CEILING_DIRECTORIES": str(self.tmp)}
            if commit:
                env["MARVEL_COMMIT"] = commit
            return subprocess.run(
                [sys.executable, "-I", str(self.site / "scripts" / script.name), str(self.marvel), *extra],
                env=env, capture_output=True, text=True, errors="replace", timeout=30,
            )

        def sync_ok(self, *extra):
            r = self.run_sync(*(extra or ("--media-tag", TAG)))
            self.assertEqual(r.returncode, 0, f"sync must succeed: {r.stderr}")
            return self.page_path().read_text()

        def test_writes_a_starlight_page_with_front_matter(self):
            page = self.sync_ok()
            self.assertTrue(page.startswith("---\ntitle: "))
            self.assertIn("description: ", page.split("\n---\n", 1)[0])

        def test_copies_each_command_and_its_output_verbatim_in_order(self):
            page = self.sync_ok()
            blocks = re.findall(r"```text\n(.*?)\n```", page, re.DOTALL)
            self.assertEqual(blocks, transcript_blocks(spec.transcript))

        def test_numbers_the_steps_in_transcript_order(self):
            page = self.sync_ok()
            heads = re.findall(r"^## Step (\d+): ", page, re.MULTILINE)
            self.assertEqual(heads, [str(n) for n in range(1, spec.steps + 1)])

        def test_ends_with_the_exit_after_the_last_step(self):
            page = self.sync_ok()
            exit_at = page.index("## Exit")
            self.assertGreater(exit_at, page.index(f"## Step {spec.steps}"))
            self.assertNotIn("\n## ", page[exit_at + 3:])

        def test_links_the_reference_page_of_each_marvel_command(self):
            page = self.sync_ok()
            for stem in spec.commands:
                self.assertIn(f"(/reference/{stem}/)", page)
            for stem in spec.absent_reference:
                self.assertNotIn(f"(/reference/{stem}/)", page)

        def test_a_step_with_no_marvel_command_has_no_dangling_see_line(self):
            page = self.sync_ok()
            self.assertNotRegex(page, r"See \.")
            self.assertNotIn("See , ", page)

        def test_embeds_the_fixed_r2_key_of_the_named_tag(self):
            page = self.sync_ok()
            self.assertIn(f"/media/marvel/{TAG}/{spec.name}.mp4", page)
            self.assertIn(f"/media/marvel/{TAG}/{spec.name}.gif", page)
            self.assertNotIn(f"{others}.mp4", page)

        def test_the_fallback_sentence_says_the_steps_show_the_transcript_output(self):
            page = self.sync_ok()
            self.assertIn("the steps below show the same commands, with the output of the recorded transcript", page)

        def test_the_page_says_what_the_recording_does_not_show_in_a_paragraph_before_the_exit(self):
            page = self.sync_ok()
            self.assertRegex(page, NOT_SHOWN, "the script must write the section, with text, just before the exit")

        def test_a_new_media_tag_replaces_the_recorded_one(self):
            self.sync_ok()
            other = "alpha-20261202-000000-1234567"
            page = self.sync_ok("--media-tag", other)
            self.assertIn(f"/media/marvel/{other}/{spec.name}.mp4", page)
            self.assertNotIn(TAG, page)

        def test_the_key_scheme_is_the_one_media_sh_writes(self):
            self.assertIn('key="media/marvel/${tag}/${name}"', read(MEDIA_SCRIPT))
            self.assertIn(f"/media/marvel/{TAG}/{spec.name}.mp4", self.sync_ok())

        def test_the_page_names_the_marvel_commit_it_was_copied_from(self):
            self.assertIn(COMMIT[:8], self.sync_ok())

        def test_records_the_source_and_the_media_tag(self):
            self.sync_ok()
            self.assertEqual(
                (self.site / f"{spec.name}-source.txt").read_text(),
                "repository: ArcavenAE/marvel\n"
                f"commit: {COMMIT}\n"
                f"path: docs/media/{spec.name}.txt\n"
                f"media_tag: {TAG}\n",
            )

        def test_keeps_the_recorded_media_tag_when_none_is_given(self):
            self.sync_ok()
            r = self.run_sync()
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(f"/media/marvel/{TAG}/{spec.name}.mp4", self.page_path().read_text())

        def test_a_run_with_no_recorded_tag_and_none_given_fails(self):
            r = self.run_sync()
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("media tag", r.stderr)
            self.assertFalse(self.page_path().exists())

        def test_rerunning_on_unchanged_input_changes_nothing(self):
            self.assertEqual(self.sync_ok(), self.sync_ok())

        def test_refuses_a_tag_that_could_change_the_key(self):
            for bad in ("", "../x", "a/b", "a b", ".hidden", "v1;id", "-x"):
                with self.subTest(tag=bad):
                    r = self.run_sync("--media-tag", bad)
                    self.assertNotEqual(r.returncode, 0)
                    self.assertIn("media tag", r.stderr)
                    self.assertFalse(self.page_path().exists())

        def test_the_tag_rule_is_the_one_media_sh_uses(self):
            rule = re.search(r"^safe='(.+)'$", read(MEDIA_SCRIPT), re.MULTILINE)
            self.assertIsNotNone(rule)
            self.assertIn(rule.group(1), read(script))

        def test_a_beat_it_has_no_text_for_stops_the_run(self):
            self.write_transcript(spec.transcript + "\n# reboot\n$ marvel reboot\nrebooted\n")
            r = self.run_sync("--media-tag", TAG)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("reboot", r.stderr)
            self.assertFalse(self.page_path().exists())

        def test_a_missing_transcript_stops_the_run(self):
            (self.marvel / "docs" / "media" / f"{spec.name}.txt").unlink()
            r = self.run_sync("--media-tag", TAG)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn(f"{spec.name}.txt", r.stderr)
            self.assertFalse(self.page_path().exists())

        def test_an_output_with_a_code_fence_does_not_close_the_block_early(self):
            first = spec.transcript.splitlines()[2]
            self.write_transcript(spec.transcript.replace(first + "\n", first + "\n```\nstray\n", 1))
            self.assertRegex(self.sync_ok(), r"````text\n")

        def test_a_checkout_with_no_commit_and_none_given_stops_the_run(self):
            r = self.run_sync("--media-tag", TAG, commit=None)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("commit", r.stderr)
            self.assertFalse(self.page_path().exists())

    Sync.__name__ = Sync.__qualname__ = f"Sync{spec.name.upper()}"

    class Committed(unittest.TestCase):
        def record(self):
            return dict(l.split(": ", 1) for l in read(source).splitlines() if ": " in l)

        def test_the_source_record_names_marvel_and_a_safe_media_tag(self):
            record = self.record()
            self.assertEqual(record.get("repository"), "ArcavenAE/marvel")
            self.assertEqual(record.get("path"), f"docs/media/{spec.name}.txt")
            self.assertRegex(record.get("commit", ""), r"^[0-9a-f]{40}$")
            self.assertRegex(record.get("media_tag", ""), r"^[A-Za-z0-9][A-Za-z0-9._-]*$")

        def test_the_page_matches_the_source_record(self):
            record = self.record()
            self.assertTrue(record.get("commit"))
            page = read(page_file)
            self.assertIn(record["commit"][:8], page)
            self.assertIn(f"/media/marvel/{record['media_tag']}/{spec.name}.mp4", page)

        def test_the_media_tag_is_the_release_that_carries_the_tape(self):
            self.assertEqual(self.record().get("media_tag"), "alpha-20261220-040405-887d3b5")

        def test_the_page_is_the_step_through_of_the_real_transcript(self):
            real = (FIXTURES / f"marvel-887d3b59-{spec.name}.txt").read_text()
            self.assertEqual(page_blocks(read(page_file)), transcript_blocks(real),
                             "the steps must be marvel's transcript at 887d3b59, command and output, in order")

        def test_the_committed_page_uses_the_transcript_wording(self):
            page = read(page_file)
            self.assertIn("the steps below show the same commands, with the output of the recorded transcript", page)

        def test_the_not_shown_section_has_text_before_the_exit(self):
            self.assertRegex(read(page_file), NOT_SHOWN)

        def test_the_page_has_its_steps_and_an_exit(self):
            page = read(page_file)
            self.assertEqual(len(re.findall(r"(?m)^## Step \d+: ", page)), spec.steps)
            self.assertIn("## Exit", page)
            self.assertNotIn("\n## ", page[page.index("## Exit") + 3:] if "## Exit" in page else "x\n## ")

        def test_the_embed_comes_with_text_that_stands_without_the_object(self):
            page = read(page_file)
            self.assertRegex(page, r'<video [^>]*controls[^>]*preload="none"')
            self.assertIn("If the recording does not play", page)

        def test_every_reference_link_has_a_page(self):
            page = read(page_file)
            self.assertTrue(page, "the page must exist")
            links = set(re.findall(r"\(/reference/([A-Za-z0-9_-]+)/\)", page))
            self.assertTrue(set(spec.commands) <= links)
            for stem in links:
                self.assertTrue((REFERENCE / f"{stem}.md").exists(), stem)

        def test_no_em_dash_and_no_banned_word(self):
            for path in (page_file, script):
                with self.subTest(file=path.name):
                    self.assertTrue(path.exists(), f"{path.name} must exist before it is scanned")
                    text = path.read_text()
                    self.assertTrue(text.strip())
                    self.assertNotIn("\u2014", text)
                    self.assertIsNone(BANNED.search(text))

    Committed.__name__ = Committed.__qualname__ = f"Committed{spec.name.upper()}"
    return Sync, Committed


SyncC1, CommittedC1 = make_sync_tests(C1)
SyncE2, CommittedE2 = make_sync_tests(E2)


class C1Page(unittest.TestCase):
    def test_the_page_says_the_recording_needs_linux_and_starts_no_marvel_daemon(self):
        page = read(DOCS / "c1-tour.md")
        self.assertIn("linux amd64", page.lower())
        self.assertRegex(page, r"scratch container or (a )?VM")
        self.assertIn("starts no marvel daemon", page)

    def test_the_page_names_the_shim_page(self):
        self.assertIn("(/director-shim/)", read(DOCS / "c1-tour.md"))


class E2Page(unittest.TestCase):
    def test_the_page_says_it_runs_on_the_simulator_with_no_login(self):
        page = read(DOCS / "e2-tour.md")
        self.assertIn("simulator", page)
        self.assertIn("no model login", page)


class Placement(unittest.TestCase):
    def test_the_sidebar_lists_both_pages_after_c3_under_start_here(self):
        self.assertIn("{ slug: 'c3-tour' }, { slug: 'c1-tour' }, { slug: 'e2-tour' }", read(ASTRO_CONFIG))

    def test_the_what_else_page_links_both_pages_after_c3(self):
        page = DOCS / "what-else.md"
        self.assertTrue(page.is_file(), "/what-else/ is absent")
        body = read(page).split("\n---\n", 1)[-1]
        links = re.findall(r"\]\((/[^)#\s]*)", body)
        for slug in ("/c1-tour/", "/e2-tour/"):
            self.assertIn(slug, links)
        self.assertEqual(links.index("/c1-tour/"), links.index("/c3-tour/") + 1)
        self.assertEqual(links.index("/e2-tour/"), links.index("/c1-tour/") + 1)

    def test_llms_lists_both_pages_once_with_a_description(self):
        text = read(ROOT / "public" / "llms.txt")
        for slug in ("c1-tour", "e2-tour"):
            lines = [l for l in text.splitlines() if f"(/{slug}/)" in l]
            self.assertEqual(len(lines), 1, slug)
            self.assertRegex(lines[0], r"\): \S")

    def test_the_use_case_pages_link_the_tours(self):
        asks = read(DOCS / "agents-ask-instead-of-stalling.md")
        self.assertIn("(/c1-tour/)", asks)
        self.assertRegex(asks, r'<video [^>]*src="/media/marvel/alpha-20261220-040405-887d3b5/c1\.mp4"')
        self.assertIn("(/e2-tour/)", read(DOCS / "keep-a-team-running-while-away.md"))


if __name__ == "__main__":
    unittest.main()
