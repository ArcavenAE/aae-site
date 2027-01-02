"""Tests for the M3 tour page: scripts/sync-marvel-m3.py and the page it writes.

The script copies the step output of marvel's committed transcript,
docs/media/m3.txt, into src/content/docs/m3-tour.md. Nothing here reaches
GitHub or Cloudflare. Needs the Python standard library only.

Run: python3 -m unittest discover -s tests -v
"""

import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_pages import sidebar_group

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "sync-marvel-m3.py"
MEDIA_SCRIPT = ROOT / "scripts" / "media.sh"
PAGE = ROOT / "src" / "content" / "docs" / "m3-tour.md"
SOURCE = ROOT / "m3-source.txt"
REFERENCE = ROOT / "src" / "content" / "docs" / "reference"

TAG = "alpha-20261201-000000-abcdef0"
COMMIT = "536322de" + "0" * 32

# The shape of marvel's docs/media/m3.txt: one "# beat" line, then each command
# as "$ command" followed by what it printed. The inject and tmux beats hold
# two commands with a blank line between them, and the tmux beat names no marvel
# command at all.
TRANSCRIPT = """# run
$ marvel run marvel-simulator
session/default/run-1795952895756 created

# list
$ marvel get sessions --columns name
AGENT NAME
run-1795952895756

# capture
$ marvel capture default/run-1795952895756
[agent simulator] starting | workspace=default team=default role= tick=3000ms
[agent simulator] context: 0.4% | tick 1 | 2026-11-29T11:48:19Z

# inject
$ marvel inject default/run-1795952895756 "note to self, ThreeDoors is a scratch fixture" --enter
injected 45 bytes and Enter into default/run-1795952895756 (socket <scratch-socket>)

$ marvel capture default/run-1795952895756
[agent simulator] starting | workspace=default team=default role= tick=3000ms
note to self, ThreeDoors is a scratch fixture

# tmux
$ tmux -L marvel-9afa59ef capture-pane -p -t %1
[agent simulator] starting | workspace=default team=default role= tick=3000ms

$ tmux -L marvel-9afa59ef send-keys -t %1 -l "typed straight into the pane"
$ tmux -L marvel-9afa59ef capture-pane -p -t %1
[agent simulator] starting | workspace=default team=default role= tick=3000ms
typed straight into the pane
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
        (self.marvel / "docs" / "media" / "m3.txt").write_text(text)

    def page_path(self):
        return self.site / "src" / "content" / "docs" / "m3-tour.md"

    def run_sync(self, *extra, marvel=None, commit=COMMIT):
        # GIT_CEILING_DIRECTORIES keeps git from finding a work tree above the
        # scratch marvel directory, so "no commit" holds under any TMPDIR.
        env = {"PATH": "/usr/bin:/bin", "HOME": str(self.tmp), "TMPDIR": str(self.tmp),
               "GIT_CEILING_DIRECTORIES": str(self.tmp)}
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
        return self.page_path().read_text()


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
        self.assertEqual(heads, ["1", "2", "3", "4", "5"])

    def test_ends_with_the_exit_after_the_last_step(self):
        page = self.sync_ok()
        exit_at = page.index("## Exit")
        self.assertGreater(exit_at, page.index("## Step 5"), "the exit follows the last step")
        self.assertNotIn("\n## ", page[exit_at + 3:], "nothing but the exit follows its heading")
        self.assertIn("marvel stop --teardown", page[exit_at:])

    def test_links_each_marvel_command_to_its_reference_page(self):
        page = self.sync_ok()
        for stem in ("marvel_run", "marvel_get", "marvel_capture", "marvel_inject", "marvel_stop"):
            self.assertIn(f"(/reference/{stem}/)", page)

    def test_a_step_with_no_marvel_command_has_no_dangling_see_line(self):
        page = self.sync_ok()
        self.assertNotRegex(page, r"See \.", "a step that types only tmux has no reference to link")
        self.assertNotIn("See , ", page)

    def test_embeds_the_fixed_r2_key_of_the_named_tag(self):
        page = self.sync_ok()
        self.assertIn(f"/media/marvel/{TAG}/m3.mp4", page)
        self.assertIn(f"/media/marvel/{TAG}/m3.gif", page)
        self.assertNotIn("e1.mp4", page)

    def test_the_fallback_sentence_says_the_steps_show_the_transcript_output(self):
        page = self.sync_ok()
        self.assertIn("the steps below show the same commands, with the output of the recorded transcript", page)
        self.assertNotIn("carry the same output as text", page)

    def test_the_page_names_the_marvel_commit_it_was_copied_from(self):
        page = self.sync_ok()
        self.assertIn(COMMIT[:8], page)

    def test_records_the_source_and_the_media_tag(self):
        self.sync_ok()
        record = (self.site / "m3-source.txt").read_text()
        self.assertEqual(
            record,
            "repository: ArcavenAE/marvel\n"
            f"commit: {COMMIT}\n"
            "path: docs/media/m3.txt\n"
            f"media_tag: {TAG}\n",
        )

    def test_keeps_the_recorded_media_tag_when_none_is_given(self):
        self.sync_ok()
        r = self.run_sync()
        self.assertEqual(r.returncode, 0, f"a repeat with no tag must reuse the record: {r.stderr}")
        self.assertIn(f"/media/marvel/{TAG}/m3.mp4", self.page_path().read_text())

    def test_a_new_media_tag_replaces_the_recorded_one(self):
        self.sync_ok()
        other = "alpha-20261202-000000-1234567"
        page = self.sync_ok("--media-tag", other)
        self.assertIn(f"/media/marvel/{other}/m3.mp4", page)
        self.assertNotIn(TAG, page)

    def test_a_run_with_no_recorded_tag_and_none_given_fails(self):
        r = self.run_sync()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("media tag", r.stderr)
        self.assertFalse(self.page_path().exists())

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
                self.assertFalse(self.page_path().exists())

    def test_the_tag_rule_is_the_one_media_sh_uses(self):
        rule = re.search(r"^safe='(.+)'$", read(MEDIA_SCRIPT), re.MULTILINE)
        self.assertIsNotNone(rule, "media.sh must keep its safe-name rule")
        self.assertIn(rule.group(1), read(SCRIPT), "the sync script must use the same rule")

    def test_the_key_scheme_is_the_one_media_sh_writes(self):
        self.assertIn('key="media/marvel/${tag}/${name}"', read(MEDIA_SCRIPT))
        page = self.sync_ok()
        self.assertIn(f"/media/marvel/{TAG}/m3.mp4", page)

    def test_a_beat_it_has_no_text_for_stops_the_run(self):
        self.write_transcript(TRANSCRIPT + "\n# kill\n$ marvel kill demo/crew-worker-g1-1\nkilled\n")
        r = self.run_sync("--media-tag", TAG)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("kill", r.stderr)
        self.assertFalse(self.page_path().exists())

    def test_a_missing_transcript_stops_the_run(self):
        (self.marvel / "docs" / "media" / "m3.txt").unlink()
        r = self.run_sync("--media-tag", TAG)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("m3.txt", r.stderr)
        self.assertFalse(self.page_path().exists())

    def test_an_output_with_a_code_fence_does_not_close_the_block_early(self):
        self.write_transcript(TRANSCRIPT.replace("created\n", "created\n```\nstray\n"))
        page = self.sync_ok()
        self.assertRegex(page, r"````text\n")

    def test_a_checkout_with_no_commit_and_none_given_stops_the_run(self):
        r = self.run_sync("--media-tag", TAG, commit=None)
        self.assertNotEqual(r.returncode, 0, "no commit to record means no page")
        self.assertIn("commit", r.stderr)
        self.assertFalse(self.page_path().exists())


class CommittedPage(unittest.TestCase):
    def test_the_source_record_names_marvel_and_a_safe_media_tag(self):
        record = source_record()
        self.assertEqual(record.get("repository"), "ArcavenAE/marvel")
        self.assertEqual(record.get("path"), "docs/media/m3.txt")
        self.assertRegex(record.get("commit", ""), r"^[0-9a-f]{40}$")
        self.assertRegex(record.get("media_tag", ""), r"^[A-Za-z0-9][A-Za-z0-9._-]*$")

    # Guards, outside the red count: a re-point of the M3 media changes the media
    # tag and nothing else. They pass before and after a re-point.
    def test_a_repoint_changes_only_the_media_tag_of_the_source_record(self):
        record = source_record()
        self.assertEqual(record.get("commit"), "536322de8f7aa56507971e7de6c237332815ce39")
        self.assertEqual(record.get("path"), "docs/media/m3.txt")
        self.assertEqual(record.get("repository"), "ArcavenAE/marvel")

    def test_a_repoint_changes_only_the_media_key_of_the_page(self):
        tag = source_record().get("media_tag", "")
        self.assertRegex(tag, r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
        page = read(PAGE).replace(tag, "@TAG@")
        self.assertEqual(page.count("@TAG@"), 2, "the tag appears in the video and GIF keys only")
        self.assertEqual(
            hashlib.sha256(page.encode()).hexdigest(),
            "ab61c9a39c717cccfe3bc3dd74968541c2a9d293341f6f7435542b5ea1fc471e",
            "the M3 page, tag aside, is the one merged at bfd4ae11",
        )

    def test_the_page_matches_the_source_record(self):
        record = source_record()
        self.assertTrue(record.get("commit"), "the source record must name a commit")
        self.assertTrue(record.get("media_tag"), "the source record must name a media tag")
        page = read(PAGE)
        self.assertIn(record["commit"][:8], page)
        self.assertIn(f"/media/marvel/{record['media_tag']}/m3.mp4", page)

    def test_the_page_is_the_step_through_of_the_m3_demo(self):
        page = read(PAGE)
        self.assertRegex(page, r"(?m)^## Step 1: ")
        self.assertIn("marvel capture", page)
        self.assertIn("marvel inject", page)
        self.assertIn("tmux -L", page)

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
        self.assertGreaterEqual(len(re.findall(r"(?m)^## Step \d+: ", page)), 5,
                                "the steps must carry the page with no media")

    def test_every_reference_link_has_a_page(self):
        record = source_record()
        self.assertTrue(PAGE.exists(), "the page must exist")
        self.assertTrue(record.get("commit"), "the source record must name a commit")
        self.assertIn(record["commit"][:8], read(PAGE),
                      "the page must be the synced one, which carries the source commit")
        links = set(re.findall(r"\(/reference/([A-Za-z0-9_-]+)/\)", read(PAGE)))
        self.assertTrue({"marvel_run", "marvel_get", "marvel_capture", "marvel_inject"} <= links,
                        "the page must link the commands of its steps")
        for stem in links:
            with self.subTest(page=stem):
                self.assertTrue((REFERENCE / f"{stem}.md").exists())

    def test_the_sidebar_lists_the_page_after_e1(self):
        slugs = sidebar_group("See and move between your agents") or []
        self.assertIn("m3-tour", slugs)
        self.assertEqual(slugs.index("m3-tour"), slugs.index("e1-tour") + 1)

    def test_no_em_dash_and_no_banned_word(self):
        for path in (PAGE, SCRIPT):
            with self.subTest(file=path.name):
                self.assertTrue(path.exists(), f"{path.name} must exist before it is scanned")
                text = path.read_text()
                self.assertTrue(text.strip(), f"{path.name} must not be empty")
                self.assertNotIn("\u2014", text)
                self.assertIsNone(BANNED.search(text))


if __name__ == "__main__":
    unittest.main()
