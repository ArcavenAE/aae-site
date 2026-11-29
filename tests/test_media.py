"""Tests for the tape media upload: scripts/media.sh and .github/workflows/media.yml.

gh and aws are stand-ins that record each call, so nothing here reaches GitHub or
Cloudflare. Needs the Python standard library, bash, sha256sum and yq.

Run: python3 -m unittest discover -s tests -v
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "media.sh"
WORKFLOW = ROOT / ".github" / "workflows" / "media.yml"
SITE_WORKFLOW = ROOT / ".github" / "workflows" / "site.yml"

TAG = "alpha-20261128-172122-6bcedac"
ACCOUNT = "acct123"
BUCKET = "bucket-under-test"
ENDPOINT = f"https://{ACCOUNT}.r2.cloudflarestorage.com"

GH_STUB = """
import json, os, sys
with open(os.environ["STUB_LOG"], "a") as log:
    log.write(json.dumps({"tool": "gh", "argv": sys.argv[1:]}) + "\\n")
sys.exit(int(os.environ.get("STUB_GH_RC", "0")))
"""

# put-object fails for the file names in STUB_PUT_FAILS, as R2 does for a key
# that exists. head-object prints STUB_HEAD_SHA, or the sha256 the file under
# STUB_MEDIA has when STUB_HEAD_SHA is "same".
AWS_STUB = """
import hashlib, json, os, sys
argv = sys.argv[1:]
config = os.environ.get("AWS_CONFIG_FILE", "")
text = open(config).read() if config and os.path.exists(config) else ""
with open(os.environ["STUB_LOG"], "a") as log:
    log.write(json.dumps({
        "tool": "aws", "argv": argv, "config": text,
        "request_checksum": os.environ.get("AWS_REQUEST_CHECKSUM_CALCULATION"),
        "response_checksum": os.environ.get("AWS_RESPONSE_CHECKSUM_VALIDATION"),
    }) + "\\n")
name = argv[argv.index("--key") + 1].rsplit("/", 1)[-1]
if "put-object" in argv:
    if name in os.environ.get("STUB_PUT_FAILS", "").split():
        sys.stderr.write("stub: PreconditionFailed\\n")
        sys.exit(254)
    sys.exit(0)
if "head-object" in argv:
    want = os.environ.get("STUB_HEAD_SHA", "")
    if not want:
        sys.stderr.write("stub: head refused\\n")
        sys.exit(254)
    if want == "same":
        with open(os.path.join(os.environ["STUB_MEDIA"], name), "rb") as f:
            want = hashlib.sha256(f.read()).hexdigest()
    print(want)
    sys.exit(0)
sys.exit(97)
"""


def option(argv, flag):
    return argv[argv.index(flag) + 1] if flag in argv else None


class ScriptCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.stubs = self.tmp / "stubs"
        self.media = self.tmp / "media"
        self.home = self.tmp / "home"
        for d in (self.stubs, self.media, self.home):
            d.mkdir()
        self.log = self.tmp / "calls.jsonl"
        for name, body in (("gh", GH_STUB), ("aws", AWS_STUB)):
            stub = self.stubs / name
            stub.write_text(f"#!{sys.executable}\n{body}")
            stub.chmod(0o755)
        # No /usr/local/bin and no Homebrew: only the stand-ins answer to gh and aws.
        self.path = f"{self.stubs}:/usr/bin:/bin:/sbin"
        for name in ("gh", "aws"):
            self.assertEqual(shutil.which(name, path=self.path), str(self.stubs / name))

    def files(self, *names):
        for name in names:
            (self.media / name).write_bytes(f"bytes of {name}".encode())

    def run_media(self, command, tag=TAG, **env):
        full = {
            "PATH": self.path,
            "HOME": str(self.home),
            "TMPDIR": str(self.tmp),
            "STUB_LOG": str(self.log),
            "STUB_MEDIA": str(self.media),
            "CLOUDFLARE_ACCOUNT_ID": ACCOUNT,
            "R2_BUCKET": BUCKET,
        }
        full.update(env)
        full = {k: v for k, v in full.items() if v is not None}
        return subprocess.run(
            ["bash", str(SCRIPT), command, tag, str(self.media)],
            env=full, capture_output=True, text=True, errors="replace", timeout=30,
        )

    def calls(self, tool):
        if not self.log.exists():
            return []
        rows = [json.loads(line) for line in self.log.read_text().splitlines()]
        return [row for row in rows if row["tool"] == tool]

    def puts(self):
        return [c for c in self.calls("aws") if "put-object" in c["argv"]]


class Fetch(ScriptCase):
    def test_downloads_the_mp4_and_gif_assets_of_the_named_marvel_release(self):
        r = self.run_media("fetch")
        self.assertEqual(r.returncode, 0, f"fetch must succeed for a good tag: {r.stderr}")
        calls = self.calls("gh")
        self.assertEqual(len(calls), 1, "fetch must call gh exactly once")
        argv = calls[0]["argv"]
        self.assertEqual(argv[:3], ["release", "download", TAG])
        self.assertEqual(option(argv, "--repo"), "ArcavenAE/marvel")
        self.assertEqual(option(argv, "--dir"), str(self.media))
        patterns = [argv[i + 1] for i, a in enumerate(argv) if a == "--pattern"]
        self.assertEqual(sorted(patterns), ["*.gif", "*.mp4"])

    def test_refuses_a_tag_that_could_change_the_key_or_the_command(self):
        for bad in ("", "-R", "../x", "a/b", "a b", ".hidden", "v1\nv2", "v1;id"):
            with self.subTest(tag=bad):
                r = self.run_media("fetch", tag=bad)
                self.assertNotEqual(r.returncode, 0, "a bad tag must fail the fetch")
                self.assertIn("bad tag", r.stderr, "the refusal must say the tag is bad")
                self.assertEqual(self.calls("gh"), [], "a bad tag must not reach gh")

    def test_fails_when_the_download_fails(self):
        r = self.run_media("fetch", STUB_GH_RC="1")
        self.assertEqual(r.returncode, 1, f"a failed download must fail the fetch: {r.stderr}")
        self.assertEqual(len(self.calls("gh")), 1)


class Upload(ScriptCase):
    def test_puts_each_file_under_the_tag_without_overwriting(self):
        self.files("e1.mp4", "e1.gif")
        r = self.run_media("upload")
        self.assertEqual(r.returncode, 0, f"upload must succeed: {r.stderr}")
        puts = {option(c["argv"], "--key"): c["argv"] for c in self.puts()}
        self.assertEqual(
            sorted(puts),
            [f"media/marvel/{TAG}/e1.gif", f"media/marvel/{TAG}/e1.mp4"],
            "each file must go to media/marvel/<tag>/<name>",
        )
        for name, kind in (("e1.mp4", "video/mp4"), ("e1.gif", "image/gif")):
            argv = puts[f"media/marvel/{TAG}/{name}"]
            self.assertEqual(argv[:2], ["s3api", "put-object"])
            self.assertEqual(option(argv, "--endpoint-url"), ENDPOINT)
            self.assertEqual(option(argv, "--bucket"), BUCKET)
            self.assertEqual(option(argv, "--body"), str(self.media / name))
            self.assertEqual(option(argv, "--content-type"), kind)
            self.assertEqual(
                option(argv, "--cache-control"), "public, max-age=31536000, immutable"
            )
            self.assertEqual(option(argv, "--if-none-match"), "*", "R2 must refuse an existing key")
            digest = hashlib.sha256((self.media / name).read_bytes()).hexdigest()
            self.assertEqual(option(argv, "--metadata"), f"sha256={digest}")

    def test_uploads_a_second_tape_with_no_change_to_the_script(self):
        self.files("e1.mp4", "e1.gif", "e2.mp4", "e2.gif")
        r = self.run_media("upload")
        self.assertEqual(r.returncode, 0, f"upload must succeed: {r.stderr}")
        self.assertEqual(len(self.puts()), 4, "every mp4 and gif must be uploaded")

    def test_leaves_other_files_alone(self):
        self.files("e1.mp4", "e1.gif", "notes.txt")
        r = self.run_media("upload")
        self.assertEqual(r.returncode, 0, f"upload must succeed: {r.stderr}")
        keys = [option(c["argv"], "--key") for c in self.puts()]
        self.assertEqual(len(keys), 2, "only mp4 and gif files may be uploaded")

    def test_talks_to_r2_in_path_style_with_checksums_only_when_required(self):
        self.files("e1.mp4", "e1.gif")
        r = self.run_media("upload")
        self.assertEqual(r.returncode, 0, f"upload must succeed: {r.stderr}")
        calls = self.calls("aws")
        self.assertTrue(calls, "upload must call aws")
        for c in calls:
            self.assertRegex(
                c["config"], r"addressing_style\s*=\s*path",
                "the bucket must stay in the path, so only the account host is needed",
            )
            self.assertEqual(c["request_checksum"], "when_required")
            self.assertEqual(c["response_checksum"], "when_required")

    def test_refuses_to_upload_when_the_gif_or_the_mp4_is_missing(self):
        for present, missing in (("e1.mp4", "gif"), ("e1.gif", "mp4")):
            with self.subTest(missing=missing):
                shutil.rmtree(self.media)
                self.media.mkdir()
                self.files(present)
                r = self.run_media("upload")
                self.assertNotEqual(r.returncode, 0, "a half set of media must fail")
                self.assertIn(f"no .{missing} file", r.stderr)
                self.assertEqual(self.calls("aws"), [], "nothing may be uploaded")

    def test_refuses_an_unsafe_file_name_before_uploading_anything(self):
        self.files("e1.mp4", "e1.gif", "a b.mp4")
        r = self.run_media("upload")
        self.assertNotEqual(r.returncode, 0, "an unsafe file name must fail the upload")
        self.assertIn("bad file name", r.stderr)
        self.assertEqual(self.calls("aws"), [], "nothing may be uploaded")

    def test_refuses_a_bad_tag_before_uploading_anything(self):
        self.files("e1.mp4", "e1.gif")
        r = self.run_media("upload", tag="a/b")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("bad tag", r.stderr)
        self.assertEqual(self.calls("aws"), [])

    def test_names_the_missing_setting_and_calls_nothing(self):
        self.files("e1.mp4", "e1.gif")
        for name in ("CLOUDFLARE_ACCOUNT_ID", "R2_BUCKET"):
            for value in (None, ""):
                with self.subTest(setting=name, value=value):
                    r = self.run_media("upload", **{name: value})
                    self.assertNotEqual(r.returncode, 0, "a missing setting must fail")
                    self.assertIn(f"{name} is not set", r.stderr)
                    self.assertEqual(self.calls("aws"), [])

    def test_a_rerun_accepts_an_object_with_the_same_content_and_goes_on(self):
        self.files("e1.mp4", "e1.gif")
        r = self.run_media("upload", STUB_PUT_FAILS="e1.mp4 e1.gif", STUB_HEAD_SHA="same")
        self.assertEqual(r.returncode, 0, f"the same content must pass a rerun: {r.stderr}")
        self.assertEqual(r.stdout.count("already uploaded"), 2)
        self.assertEqual(len(self.puts()), 2, "the second file must still be tried")
        heads = [c["argv"] for c in self.calls("aws") if "head-object" in c["argv"]]
        self.assertEqual(len(heads), 2)
        for argv in heads:
            self.assertEqual(option(argv, "--endpoint-url"), ENDPOINT)
            self.assertEqual(option(argv, "--bucket"), BUCKET)
            self.assertEqual(option(argv, "--query"), "Metadata.sha256")
            self.assertEqual(option(argv, "--output"), "text")

    def test_fails_when_an_existing_object_has_different_content(self):
        self.files("e1.mp4", "e1.gif")
        for stored in ("0" * 64, "None"):
            with self.subTest(stored=stored):
                r = self.run_media(
                    "upload", STUB_PUT_FAILS="e1.mp4 e1.gif", STUB_HEAD_SHA=stored
                )
                self.assertNotEqual(r.returncode, 0, "different content must fail")
                self.assertIn("differs", r.stderr)

    def test_fails_and_shows_the_upload_error_when_the_object_cannot_be_read(self):
        self.files("e1.mp4", "e1.gif")
        r = self.run_media("upload", STUB_PUT_FAILS="e1.mp4 e1.gif")
        self.assertNotEqual(r.returncode, 0, "an unread object must fail the upload")
        self.assertIn("upload failed", r.stderr)
        self.assertIn("PreconditionFailed", r.stderr, "the upload error must be shown")

    def test_never_calls_anything_but_put_and_head(self):
        self.files("e1.mp4", "e1.gif")
        self.run_media("upload", STUB_PUT_FAILS="e1.mp4", STUB_HEAD_SHA="same")
        verbs = {c["argv"][1] for c in self.calls("aws")}
        self.assertEqual(verbs, {"put-object", "head-object"})

    def test_refuses_an_unknown_command(self):
        r = self.run_media("delete")
        self.assertEqual(r.returncode, 2, "an unknown command must be a usage error")
        self.assertIn("usage:", r.stderr)


class Workflow(unittest.TestCase):
    def load(self, path):
        self.assertTrue(path.exists(), f"{path.relative_to(ROOT)} is missing")
        yq = shutil.which("yq")
        self.assertIsNotNone(yq, "yq is needed to read the workflow")
        r = subprocess.run(
            [yq, "-o=json", ".", str(path)], capture_output=True, text=True, timeout=30
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def job(self):
        jobs = self.load(WORKFLOW)["jobs"]
        self.assertEqual(len(jobs), 1, "the workflow adds exactly one job")
        return next(iter(jobs.values()))

    def step(self, needle):
        found = [s for s in self.job()["steps"] if needle in s.get("run", "")]
        self.assertEqual(len(found), 1, f"exactly one step must run {needle!r}")
        return found[0]

    def test_starts_only_by_hand_with_a_required_release_tag(self):
        triggers = self.load(WORKFLOW)["on"]
        self.assertEqual(list(triggers), ["workflow_dispatch"], "no push or PR may start it")
        self.assertIs(triggers["workflow_dispatch"]["inputs"]["tag"]["required"], True)

    def test_runs_only_on_main_behind_cf_ready_in_production(self):
        job = self.job()
        self.assertEqual(
            job.get("if"), "github.ref == 'refs/heads/main' && vars.CF_READY == 'true'"
        )
        self.assertEqual(job.get("environment"), "production")

    def test_holds_read_permission_only(self):
        self.assertEqual(self.load(WORKFLOW)["permissions"], {"contents": "read"})
        self.assertNotIn("permissions", self.job(), "the job may not widen permissions")

    def test_does_not_cancel_an_upload_in_progress(self):
        concurrency = self.load(WORKFLOW)["concurrency"]
        self.assertEqual(concurrency["group"], "media")
        self.assertIs(concurrency["cancel-in-progress"], False)

    def test_pins_every_action_to_a_commit(self):
        uses = [s["uses"] for s in self.job()["steps"] if "uses" in s]
        self.assertTrue(uses)
        for ref in uses:
            self.assertRegex(ref, r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")

    def test_blocks_egress_first_and_allows_only_the_download_and_upload_hosts(self):
        first = self.job()["steps"][0]
        self.assertTrue(first.get("uses", "").startswith("step-security/harden-runner@"))
        self.assertEqual(first["with"]["egress-policy"], "block")
        self.assertEqual(
            sorted(re.findall(r"(?:\$\{\{[^}]*\}\})?[^\s$]+:443", first["with"]["allowed-endpoints"])),
            sorted([
                "${{ vars.CLOUDFLARE_ACCOUNT_ID }}.r2.cloudflarestorage.com:443",
                "api.github.com:443",
                "github.com:443",
                "release-assets.githubusercontent.com:443",
            ]),
        )

    def test_checks_out_without_keeping_the_token(self):
        found = [s for s in self.job()["steps"] if s.get("uses", "").startswith("actions/checkout@")]
        self.assertEqual(len(found), 1)
        self.assertIs(found[0]["with"]["persist-credentials"], False)

    def test_gives_the_r2_keys_to_the_upload_step_and_nowhere_else(self):
        upload = self.step("scripts/media.sh upload")
        self.assertEqual(
            upload["env"],
            {
                "AWS_ACCESS_KEY_ID": "${{ secrets.R2_ACCESS_KEY_ID }}",
                "AWS_SECRET_ACCESS_KEY": "${{ secrets.R2_SECRET_ACCESS_KEY }}",
                "AWS_DEFAULT_REGION": "auto",
                "CLOUDFLARE_ACCOUNT_ID": "${{ vars.CLOUDFLARE_ACCOUNT_ID }}",
                "R2_BUCKET": "${{ vars.R2_BUCKET }}",
            },
        )
        text = json.dumps(self.load(WORKFLOW))
        self.assertEqual(text.count("secrets."), 2, "no other secret and no other place")

    def test_downloads_with_the_run_token_before_it_uploads(self):
        fetch = self.step("scripts/media.sh fetch")
        self.assertEqual(fetch["env"], {"GH_TOKEN": "${{ github.token }}"})
        steps = self.job()["steps"]
        self.assertLess(steps.index(fetch), steps.index(self.step("scripts/media.sh upload")))

    def test_passes_the_tag_to_the_shell_through_the_environment(self):
        self.assertEqual(self.job()["env"], {"TAG": "${{ inputs.tag }}"})
        for s in self.job()["steps"]:
            self.assertNotIn("${{", s.get("run", ""), "no expression inside a run block")
        for command in ("fetch", "upload"):
            self.assertIn(f'scripts/media.sh {command} "$TAG" ', self.step(f"media.sh {command}")["run"])

    def test_the_site_build_runs_these_tests(self):
        runs = [s.get("run", "") for s in self.load(SITE_WORKFLOW)["jobs"]["build"]["steps"]]
        self.assertIn("python3 -m unittest discover -s tests -v", [r.strip() for r in runs])


if __name__ == "__main__":
    unittest.main()
