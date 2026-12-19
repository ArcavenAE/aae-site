"""Holds every committed transcript to the evidence rules of a public site.

A transcript a public page cites must start with its command, date and source
commit, and must name only localhost and .example hosts and no environment
value, so a run taken on a live bus or a real machine cannot leak onto the
site. scripts/capture.sh writes the transcripts, and refuses to start when a
MARVEL_, DIRECTOR_ or NATS_ variable is set, so it cannot reach a live bus.

The transcript directory is transcripts/ unless TRANSCRIPTS_DIR names another,
which is how the fixtures under tests/fixtures/transcripts show each rule
failing for its reason. With no transcript committed yet, the committed check
passes and prints a notice, and test_an_empty_directory_is_reported_empty pins
that the empty case is detected, not mistaken for a pass over real files.

Run: python3 -m unittest discover -s tests -v
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "capture.sh"
FIXTURES = ROOT / "tests" / "fixtures" / "transcripts"
TRANSCRIPTS = Path(os.environ.get("TRANSCRIPTS_DIR") or ROOT / "transcripts")

HEADER = [
    ("command", re.compile(r"^# command: \S.*$")),
    ("date", re.compile(r"^# date: \d{4}-\d{2}-\d{2}$")),
    ("commit", re.compile(r"^# commit: [0-9a-f]{40}$")),
]
# Schemes whose "host" is a team or workspace name, not a network host.
NAME_SCHEMES = {"agent", "role", "broadcast", "global"}
URL = re.compile(r"\b([A-Za-z][A-Za-z0-9+.-]*)://(?:[^/\s@]*@)?(\[[0-9a-fA-F:]+\]|[^/\s:?#]+)")
IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
ENV_VALUE = re.compile(r"\b(?:(?:MARVEL|DIRECTOR|NATS)_[A-Z0-9_]+|HOME|TMPDIR|TMUX_TMPDIR|USER|LOGNAME|PATH|SHELL)=\S")
HOST_PATH = re.compile(r"(?:/Users/|/home/|/private/tmp/|/var/folders/|/tmp/)")


def host_allowed(host):
    host = host.strip("[]").lower()
    return host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".example") or host == "example"


def problems_in(path):
    """Each way one transcript breaks a rule, as strings naming the rule."""
    out = []
    lines = path.read_text().splitlines()
    for i, (name, pattern) in enumerate(HEADER):
        if i >= len(lines) or not pattern.match(lines[i]):
            out.append(f"{path.name}: header line {i + 1} must be the {name} ({pattern.pattern})")
    for n, line in enumerate(lines, 1):
        for scheme, host in URL.findall(line):
            if scheme.lower() not in NAME_SCHEMES and not host_allowed(host):
                out.append(f"{path.name}:{n}: host {host} is not localhost or .example")
        for ip in IPV4.findall(line):
            if ip != "127.0.0.1":
                out.append(f"{path.name}:{n}: address {ip} is not localhost")
        if ENV_VALUE.search(line):
            out.append(f"{path.name}:{n}: an environment value")
        if HOST_PATH.search(line):
            out.append(f"{path.name}:{n}: a path from the recording host")
    return out


def check_dir(directory):
    """(count of transcripts, list of problems) for the .txt files in a directory."""
    files = sorted(Path(directory).glob("*.txt")) if Path(directory).is_dir() else []
    return len(files), [p for f in files for p in problems_in(f)]


class CommittedTranscripts(unittest.TestCase):
    def report(self, count):
        if count == 0:
            print(f"notice: no transcript under {TRANSCRIPTS}; the evidence rules checked nothing real yet", file=sys.stderr)

    def test_transcript_headers(self):
        count, problems = check_dir(TRANSCRIPTS)
        self.report(count)
        header_problems = [p for p in problems if "header line" in p]
        self.assertEqual(header_problems, [], "every transcript starts with its command, date and commit")

    def test_transcript_addresses(self):
        count, problems = check_dir(TRANSCRIPTS)
        self.report(count)
        other = [p for p in problems if "header line" not in p]
        self.assertEqual(other, [], "only localhost and .example hosts, no environment values, no host paths")


class Fixtures(unittest.TestCase):
    """Each rule is shown to fail on a fixture built for it, and to pass on a good one."""

    def test_the_good_fixture_passes(self):
        count, problems = check_dir(FIXTURES / "good")
        self.assertEqual(count, 1)
        self.assertEqual(problems, [])

    def test_a_missing_header_line_is_found(self):
        count, problems = check_dir(FIXTURES / "bad-missing-header")
        self.assertEqual(count, 1)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("header line 3 must be the commit", problems[0])

    def test_a_host_that_is_not_localhost_or_example_is_found(self):
        count, problems = check_dir(FIXTURES / "bad-host")
        self.assertEqual(count, 1)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("bus.fixture-host.net", problems[0])

    def test_an_environment_value_is_found(self):
        count, problems = check_dir(FIXTURES / "bad-env")
        self.assertEqual(count, 1)
        self.assertTrue(any("environment value" in p and ":6:" in p for p in problems), problems)
        self.assertTrue(any("environment value" in p and ":7:" in p for p in problems), problems)
        self.assertTrue(any("host" in p and "path" in p for p in problems), problems)

    def test_an_empty_directory_is_reported_empty(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(check_dir(d), (0, []))
        self.assertEqual(check_dir(FIXTURES / "no-such-directory"), (0, []))


class CaptureRefusal(unittest.TestCase):
    """scripts/capture.sh stops before it starts anything. No daemon or bus is run."""

    def setUp(self):
        self.assertTrue(SCRIPT.is_file(), "scripts/capture.sh is absent")
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        (self.tmp / "scripts").mkdir()
        shutil.copy(SCRIPT, self.tmp / "scripts" / "capture.sh")

    def run_script(self, *args, extra_env=None):
        env = {"PATH": "/usr/bin:/bin", "HOME": str(self.tmp), "TMPDIR": str(self.tmp)}
        env.update(extra_env or {})
        return subprocess.run(["/bin/bash", str(self.tmp / "scripts" / "capture.sh"), *args],
                              cwd=self.tmp, env=env, capture_output=True, text=True, timeout=30)

    def test_it_refuses_with_a_variable_of_each_prefix_set(self):
        for var in ("MARVEL_SOCKET", "DIRECTOR_TEAM", "NATS_URL"):
            with self.subTest(variable=var):
                r = self.run_script("example", extra_env={var: "x"})
                self.assertNotEqual(r.returncode, 0, "it must refuse")
                self.assertIn(var, r.stderr, "it names the variable")
                self.assertFalse((self.tmp / "transcripts").exists(), "it writes nothing")

    def test_it_refuses_without_a_name(self):
        r = self.run_script()
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse((self.tmp / "transcripts").exists())

    def test_it_refuses_a_name_that_is_a_path(self):
        for name in ("../escape", "a/b", ".hidden", "Upper"):
            with self.subTest(name=name):
                r = self.run_script(name)
                self.assertNotEqual(r.returncode, 0)
                self.assertFalse((self.tmp / "transcripts").exists())
                self.assertFalse((self.tmp.parent / "escape.txt").exists())


if __name__ == "__main__":
    unittest.main()
