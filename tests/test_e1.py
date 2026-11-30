"""Tests for the E1 step-through page: scripts/sync-marvel-e1.py and the page it writes.

The script copies the step output of marvel's committed transcript,
docs/media/e1.txt, into src/content/docs/e1-tour.md. Nothing here reaches
GitHub or Cloudflare. Needs the Python standard library only.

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
SCRIPT = ROOT / "scripts" / "sync-marvel-e1.py"
MEDIA_SCRIPT = ROOT / "scripts" / "media.sh"
PAGE = ROOT / "src" / "content" / "docs" / "e1-tour.md"
SOURCE = ROOT / "e1-source.txt"
SITE_WORKFLOW = ROOT / ".github" / "workflows" / "site.yml"
REFERENCE = ROOT / "src" / "content" / "docs" / "reference"

TAG = "alpha-20261129-075522-53f1de8"
COMMIT = "b5560a79" + "0" * 32

# The shape of marvel's docs/media/e1.txt: one "# beat" line, then each command
# as "$ command" followed by what it printed. The watch beat has blank lines
# inside its output, and the attach beat holds two commands.
TRANSCRIPT = """# get sessions
$ marvel get sessions
WORKSPACE  TEAM  ROLE        GEN  AGENT NAME            STATE
demo       crew  supervisor  1    crew-supervisor-g1-0  running
demo       crew  worker      1    crew-worker-g1-0      running

# watch
$ marvel get sessions -w
marvel get sessions    14:31:55    (every 2s)

cluster  local (rung: flag, <scratch-socket>)
bus      none

AGENT NAME            STATE    HEALTH
crew-supervisor-g1-0  running  healthy

# run
$ marvel run marvel-simulator
session/default/run-1795897915856 created

# attach
$ marvel get sessions --columns name,desk
AGENT NAME            DESK
run-1795897915856     6
crew-supervisor-g1-0  4
$ marvel attach --print 6
tmux -L marvel-8ddd04f0 attach -t %6
"""

BANNED = re.compile(
    r"comprehensive|completely|robust|seamless|cutting-edge|best of breed",
    re.IGNORECASE,
)


def read(path):
    return path.read_text() if path.exists() else ""


def source_record():
    return dict(line.split(": ", 1) for line in read(SOURCE).splitlines() if ": " in line)


class SyncCase(unittest.TestCase):
    """Runs a copy of the script in a scratch site tree, so no real file is written."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.site = self.tmp / "site"
        (self.site / "scripts").mkdir(parents=True)
        (self.site / "src" / "content" / "docs").mkdir(parents=True)
        if SCRIPT.exists():
            shutil.copy(SCRIPT, self.site / "scripts" / SCRIPT.name)
        self.marvel = self.tmp / "marvel"
        (self.marvel / "docs" / "media").mkdir(parents=True)
        self.write_transcript(TRANSCRIPT)

    def write_transcript(self, text):
        (self.marvel / "docs" / "media" / "e1.txt").write_text(text)

    def run_sync(self, *extra, marvel=None, commit=COMMIT):
        env = {"PATH": "/usr/bin:/bin", "HOME": str(self.tmp), "TMPDIR": str(self.tmp)}
        if commit:
            env["MARVEL_COMMIT"] = commit
        return subprocess.run(
            [sys.executable, "-I", str(self.site / "scripts" / SCRIPT.name),
             str(marvel or self.marvel), *extra],
            env=env, capture_output=True, text=True, errors="replace", timeout=30,
        )

    def sync_ok(self, *extra, **kw):
        r = self.run_sync(*(extra or ("--media-tag", TAG)), **kw)
        self.assertEqual(r.returncode, 0, f"sync must succeed: {r.stderr}")
        return (self.site / "src" / "content" / "docs" / "e1-tour.md").read_text()


class Sync(SyncCase):
    def test_writes_a_starlight_page_with_front_matter(self):
        page = self.sync_ok()
        self.assertTrue(page.startswith("---\ntitle: "), "the page must open with front matter")
        head = page.split("\n---\n", 1)[0]
        self.assertIn("description: ", head)

    def test_copies_each_command_and_its_output_verbatim_in_order(self):
        page = self.sync_ok()
        blocks = re.findall(r"```text\n(.*?)\n```", page, re.DOTALL)
        beats = [b.strip("\n") for b in TRANSCRIPT.split("\n# ")]
        want = []
        for beat in beats:
            lines = beat.splitlines()[1:]  # drop the "# name" line
            want.append("\n".join(lines).rstrip("\n"))
        self.assertEqual(blocks, want, "each beat must appear once, in transcript order, unchanged")

    def test_numbers_the_steps_and_orders_them_like_the_transcript(self):
        page = self.sync_ok()
        heads = re.findall(r"^## Step (\d+): ", page, re.MULTILINE)
        self.assertEqual(heads, ["1", "2", "3", "4"])

    def test_ends_with_the_exit_after_the_last_step(self):
        page = self.sync_ok()
        exit_at = page.index("## Exit")
        self.assertGreater(exit_at, page.index("## Step 4"), "the exit follows the last step")
        self.assertNotIn("\n## ", page[exit_at + 3:], "nothing but the exit follows its heading")
        self.assertIn("marvel stop --teardown", page[exit_at:])

    def test_links_each_command_to_its_reference_page(self):
        page = self.sync_ok()
        for stem in ("marvel_get", "marvel_run", "marvel_attach", "marvel_stop"):
            self.assertIn(f"(/reference/{stem}/)", page)

    def test_embeds_the_fixed_r2_key_of_the_named_tag(self):
        page = self.sync_ok()
        self.assertIn(f"/media/marvel/{TAG}/e1.mp4", page)
        self.assertIn(f"/media/marvel/{TAG}/e1.gif", page)

    def test_the_fallback_sentence_says_the_steps_show_the_transcript_output(self):
        page = self.sync_ok()
        self.assertIn("the steps below show the same commands, with the output of the recorded transcript", page)
        self.assertNotIn("carry the same output as text", page)

    def test_the_page_names_the_marvel_commit_it_was_copied_from(self):
        page = self.sync_ok()
        self.assertIn(COMMIT[:8], page)

    def test_records_the_source_and_the_media_tag(self):
        self.sync_ok()
        record = (self.site / "e1-source.txt").read_text()
        self.assertEqual(
            record,
            "repository: ArcavenAE/marvel\n"
            f"commit: {COMMIT}\n"
            "path: docs/media/e1.txt\n"
            f"media_tag: {TAG}\n",
        )

    def test_keeps_the_recorded_media_tag_when_none_is_given(self):
        self.sync_ok()
        r = self.run_sync()
        self.assertEqual(r.returncode, 0, f"a repeat with no tag must reuse the record: {r.stderr}")
        page = (self.site / "src" / "content" / "docs" / "e1-tour.md").read_text()
        self.assertIn(f"/media/marvel/{TAG}/e1.mp4", page)

    def test_a_new_media_tag_replaces_the_recorded_one(self):
        self.sync_ok()
        other = "alpha-20261201-000000-abcdef0"
        page = self.sync_ok("--media-tag", other)
        self.assertIn(f"/media/marvel/{other}/e1.mp4", page)
        self.assertNotIn(TAG, page)

    def test_a_run_with_no_recorded_tag_and_none_given_fails(self):
        r = self.run_sync()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("media tag", r.stderr)
        self.assertFalse((self.site / "src" / "content" / "docs" / "e1-tour.md").exists())

    def test_rerunning_on_unchanged_input_changes_nothing(self):
        first = self.sync_ok()
        second = self.sync_ok()
        self.assertEqual(first, second)

    def test_refuses_a_tag_that_could_change_the_key(self):
        for bad in ("", "../x", "a/b", "a b", ".hidden", "v1;id", "-x"):
            with self.subTest(tag=bad):
                r = self.run_sync("--media-tag", bad)
                self.assertNotEqual(r.returncode, 0, "a tag outside media.sh's rule must be refused")
                self.assertIn("media tag", r.stderr, "the refusal must name the tag")
                self.assertFalse((self.site / "src" / "content" / "docs" / "e1-tour.md").exists())

    def test_the_tag_rule_is_the_one_media_sh_uses(self):
        rule = re.search(r"^safe='(.+)'$", read(MEDIA_SCRIPT), re.MULTILINE)
        self.assertIsNotNone(rule, "media.sh must keep its safe-name rule")
        self.assertIn(rule.group(1), read(SCRIPT), "the sync script must use the same rule")

    def test_the_key_scheme_is_the_one_media_sh_writes(self):
        self.assertIn('key="media/marvel/${tag}/${name}"', read(MEDIA_SCRIPT))
        page = self.sync_ok()
        self.assertIn(f"/media/marvel/{TAG}/e1.mp4", page)

    def test_a_beat_it_has_no_text_for_stops_the_run(self):
        self.write_transcript(TRANSCRIPT + "\n# kill\n$ marvel kill demo/crew-worker-g1-1\nkilled\n")
        r = self.run_sync("--media-tag", TAG)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("kill", r.stderr)
        self.assertFalse((self.site / "src" / "content" / "docs" / "e1-tour.md").exists())

    def test_a_missing_transcript_stops_the_run(self):
        (self.marvel / "docs" / "media" / "e1.txt").unlink()
        r = self.run_sync("--media-tag", TAG)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("e1.txt", r.stderr)
        self.assertFalse((self.site / "src" / "content" / "docs" / "e1-tour.md").exists())

    def test_an_output_with_a_code_fence_does_not_close_the_block_early(self):
        self.write_transcript(TRANSCRIPT.replace("created\n", "created\n```\nstray\n"))
        page = self.sync_ok()
        self.assertRegex(page, r"````text\n")

    def test_a_checkout_with_no_commit_and_none_given_stops_the_run(self):
        r = self.run_sync("--media-tag", TAG, commit=None)
        self.assertNotEqual(r.returncode, 0, "no commit to record means no page")
        self.assertIn("commit", r.stderr)
        self.assertFalse((self.site / "src" / "content" / "docs" / "e1-tour.md").exists())


class CommittedPage(unittest.TestCase):
    def test_the_source_record_names_marvel_and_a_safe_media_tag(self):
        record = source_record()
        self.assertEqual(record.get("repository"), "ArcavenAE/marvel")
        self.assertEqual(record.get("path"), "docs/media/e1.txt")
        self.assertRegex(record.get("commit", ""), r"^[0-9a-f]{40}$")
        self.assertRegex(record.get("media_tag", ""), r"^[A-Za-z0-9][A-Za-z0-9._-]*$")

    def test_the_page_matches_the_source_record(self):
        record = source_record()
        self.assertTrue(record.get("commit"), "the source record must name a commit")
        self.assertTrue(record.get("media_tag"), "the source record must name a media tag")
        page = read(PAGE)
        self.assertIn(record["commit"][:8], page)
        self.assertIn(f"/media/marvel/{record['media_tag']}/e1.mp4", page)

    def test_the_page_is_the_step_through_and_not_the_placeholder(self):
        page = read(PAGE)
        self.assertNotIn("placeholder", page)
        self.assertRegex(page, r"(?m)^## Step 1: ")
        self.assertIn("marvel get sessions", page)
        self.assertIn("marvel attach --print", page)

    def test_the_committed_page_uses_the_transcript_wording(self):
        page = read(PAGE)
        self.assertIn("the steps below show the same commands, with the output of the recorded transcript", page)
        self.assertNotIn("carry the same output as text", page)

    def test_the_page_ends_with_the_exit(self):
        page = read(PAGE)
        self.assertIn("## Exit", page)
        self.assertNotIn("\n## ", page[page.index("## Exit") + 3:] if "## Exit" in page else "x\n## ")

    def test_the_embed_comes_with_text_that_stands_without_the_object(self):
        page = read(PAGE)
        self.assertRegex(page, r'<video [^>]*controls[^>]*preload="none"')
        self.assertIn("If the recording does not play", page)
        self.assertGreaterEqual(len(re.findall(r"(?m)^## Step \d+: ", page)), 4,
                                "the steps must carry the page with no media")

    def test_every_reference_link_has_a_page(self):
        record = source_record()
        self.assertTrue(PAGE.exists(), "the page must exist")
        self.assertTrue(record.get("commit"), "the source record must name a commit")
        self.assertIn(record["commit"][:8], read(PAGE),
                      "the page must be the synced one, which carries the source commit")
        links = set(re.findall(r"\(/reference/([A-Za-z0-9_-]+)/\)", read(PAGE)))
        self.assertTrue({"marvel_get", "marvel_run", "marvel_attach"} <= links,
                        "the page must link the commands of its steps")
        for stem in links:
            with self.subTest(page=stem):
                self.assertTrue((REFERENCE / f"{stem}.md").exists())

    def test_no_em_dash_and_no_banned_word(self):
        for path in (PAGE, SCRIPT):
            with self.subTest(file=path.name):
                self.assertTrue(path.exists(), f"{path.name} must exist before it is scanned")
                text = path.read_text()
                self.assertTrue(text.strip(), f"{path.name} must not be empty")
                self.assertNotIn("\u2014", text)
                self.assertIsNone(BANNED.search(text))


class Workflow(unittest.TestCase):
    def test_the_link_check_skips_the_media_that_the_site_does_not_serve_yet(self):
        text = read(SITE_WORKFLOW)
        self.assertIn("--exclude '/media/'", text)
        self.assertNotIn("--exclude '/media/marvel/'", text)


if __name__ == "__main__":
    unittest.main()
