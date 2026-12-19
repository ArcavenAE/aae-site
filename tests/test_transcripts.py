"""Holds every committed transcript to the evidence rules of a public site.

A transcript a public page cites must start with its command, date and source
commit, and must name only localhost and .example hosts and no environment
value, so a run taken on a live bus or a real machine cannot leak onto the
site. scripts/capture.sh writes the transcripts, and refuses to start when a
MARVEL_, DIRECTOR_ or NATS_ variable is set, so it cannot reach a live bus.

The transcript directory is transcripts/ unless TRANSCRIPTS_DIR names another,
which is how the fixtures under tests/fixtures/transcripts show each rule
failing for its reason. A check over no transcript fails, so the committed
checks stay red until the first real capture is committed, and
test_an_empty_directory_is_reported_empty pins that the empty case is detected.

Run: python3 -m unittest discover -s tests -v
"""

import datetime
import ipaddress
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
# Any NAME=value assignment, either case, with a value. A flag (--flag=value) and a
# query string (?a=b&c=d) are not assignments, so a name after "-", "?", "&", "." or
# "$" is left alone.
ENV_VALUE = re.compile(r"(?<![\w$.\-?&])[A-Za-z_][A-Za-z0-9_]*=\S")
# A flag value can carry a secret, so -NAME=value and --NAME=value are refused when NAME contains one of these words.
SECRET_FLAG = re.compile(r"(?<![\w-])-{1,2}[A-Za-z0-9_.-]*(?:token|key|secret|pass|auth)[A-Za-z0-9_.-]*=", re.IGNORECASE)
HOST_PATH = re.compile(r"(?:/Users/|/home/|/private/tmp/|/var/folders/|/tmp/)")


# File suffixes that are not top-level domains, so "server.go:120" is a file and line.
# sh, py, rs and md are country domains, so "box.sh:22" is a host and port.
SOURCE_SUFFIXES = {"go", "js", "ts", "mjs", "toml", "json", "yaml", "yml", "html", "css", "txt"}
BARE_V6 = re.compile(r"(?<![\w:.\[])[0-9A-Fa-f:]{3,45}(?![\w:])")
HOST_PORT = re.compile(
    r"(?<![\w./:-])((?:[A-Za-z0-9][A-Za-z0-9-]*(?:\.[A-Za-z0-9-]+)+|[A-Za-z][A-Za-z0-9-]*)):(\d{2,5})\b"
)


def host_allowed(host):
    host = host.strip("[]").lower()
    return host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".example")


def is_ipv4(text):
    return bool(re.fullmatch(r"(?:\d{1,3}\.){3}\d{1,3}", text))


def problems_in(path):
    """Each way one transcript breaks a rule, as strings naming the rule."""
    out = []
    lines = path.read_text().splitlines()
    for i, (name, pattern) in enumerate(HEADER):
        if i >= len(lines) or not pattern.match(lines[i]):
            out.append(f"{path.name}: header {name}: line {i + 1} must match {pattern.pattern}")
    if len(lines) > 1 and HEADER[1][1].match(lines[1]):
        try:
            datetime.date.fromisoformat(lines[1].split(": ", 1)[1])
        except ValueError:
            out.append(f"{path.name}: header date: line 2 is not a real date")
    for n, line in enumerate(lines, 1):
        seen = set()

        def report(what, value):
            if value not in seen:
                seen.add(value)
                out.append(f"{path.name}:{n}: {what} {value} is not localhost or .example")

        for scheme, host in URL.findall(line):
            if scheme.lower() not in NAME_SCHEMES and not host_allowed(host):
                report("host", host.strip("[]"))
        for ip in IPV4.findall(line):
            if ip != "127.0.0.1":
                report("address", ip)
        for token in BARE_V6.findall(line):
            if "::" in token or token.count(":") == 7:
                try:
                    ip = ipaddress.ip_address(token)
                except ValueError:
                    continue
                if not ip.is_loopback:
                    report("address", token)
        for host, port in HOST_PORT.findall(line):
            suffix = host.rsplit(".", 1)[1].lower() if "." in host else ""
            if not host_allowed(host) and not is_ipv4(host) and suffix not in SOURCE_SUFFIXES:
                report("host and port", f"{host}:{port}")
        if ENV_VALUE.search(line):
            out.append(f"{path.name}:{n}: an environment value")
        flag = SECRET_FLAG.search(line)
        if flag:
            out.append(f"{path.name}:{n}: a secret flag {flag.group(0)}")
        if HOST_PATH.search(line):
            out.append(f"{path.name}:{n}: a path from the recording host")
    return out


def check_dir(directory):
    """(count of transcripts, list of problems) for the .txt files in a directory."""
    files = sorted(Path(directory).glob("*.txt")) if Path(directory).is_dir() else []
    return len(files), [p for f in files for p in problems_in(f)]


class CommittedTranscripts(unittest.TestCase):
    """A check over zero files is a failing check, so these stay red until a transcript is committed."""

    def test_transcript_headers(self):
        count, problems = check_dir(TRANSCRIPTS)
        self.assertGreater(count, 0, f"no transcript under {TRANSCRIPTS}: a check over nothing is not a pass")
        header_problems = [p for p in problems if ": header " in p]
        self.assertEqual(header_problems, [], "every transcript starts with its command, date and commit")

    def test_transcript_addresses(self):
        count, problems = check_dir(TRANSCRIPTS)
        self.assertGreater(count, 0, f"no transcript under {TRANSCRIPTS}: a check over nothing is not a pass")
        other = [p for p in problems if ": header " not in p]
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
        self.assertIn("header commit", problems[0])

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

    def one(self, directory, needle):
        count, problems = check_dir(FIXTURES / directory)
        self.assertEqual(count, 1)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(needle, problems[0])

    def test_a_host_that_only_contains_example_is_found(self):
        self.one("bad-host-example-com", "bus.example.com")

    def test_a_bare_ipv4_address_is_found(self):
        self.one("bad-ipv4-bare", "10.1.2.3")

    def test_an_ipv4_address_in_a_url_is_found(self):
        self.one("bad-ipv4-url", "10.1.2.3")

    def test_a_bare_ipv6_address_is_found(self):
        self.one("bad-ipv6-bare", "2001:db8::5")

    def test_a_bracketed_ipv6_address_in_a_url_is_found(self):
        self.one("bad-ipv6-bracketed", "2001:db8::5")

    def test_a_bare_host_and_port_is_found(self):
        self.one("bad-host-port", "bus.corp.internal:4222")

    def test_an_invalid_date_is_found(self):
        self.one("bad-date", "header date")

    def test_a_short_commit_is_found(self):
        self.one("bad-commit-short", "header commit")

    def test_an_environment_assignment_of_any_name_is_found(self):
        self.one("bad-env-assignment", "environment value")

    def test_a_prefixed_assignment_with_a_lowercase_suffix_is_found(self):
        self.one("bad-env-lowercase-suffix", "environment value")

    def test_a_host_with_no_dot_and_a_port_is_found(self):
        self.one("bad-host-undotted", "internal:8080")

    def test_a_host_whose_last_label_is_a_real_domain_suffix_is_found(self):
        self.one("bad-host-tld-suffix", "box.sh:22")

    def test_an_export_assignment_is_found(self):
        self.one("bad-env-export", "environment value")

    def test_an_assignment_in_prose_is_found(self):
        self.one("bad-env-prose", "environment value")

    def test_an_assignment_inside_a_json_string_is_found(self):
        self.one("bad-env-json-string", "environment value")

    def test_a_double_equals_is_found(self):
        self.one("bad-env-double-equals", "environment value")

    def test_a_key_value_log_line_is_found(self):
        self.one("bad-env-log-line", "environment value")

    def test_a_word_colon_number_is_found(self):
        self.one("bad-host-status-code", "status:200")

    def test_a_rust_file_and_line_is_found(self):
        self.one("bad-host-rs-file", "main.rs:40")

    def test_a_flag_whose_name_says_token_is_found(self):
        self.one("bad-flag-token", "secret flag")

    def test_a_flag_whose_name_says_secret_in_any_case_is_found(self):
        self.one("bad-flag-secret-uppercase", "secret flag")

    def test_a_single_dash_flag_whose_name_says_auth_is_found(self):
        self.one("bad-flag-single-dash-auth", "secret flag")

    def test_a_single_dash_flag_whose_name_says_token_is_found(self):
        self.one("bad-flag-single-dash-token", "secret flag")

    def test_a_flag_with_a_dot_in_a_secret_name_is_found(self):
        self.one("bad-flag-dotted-name", "secret flag")

    def test_an_empty_directory_is_reported_empty(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(check_dir(d), (0, []))
        self.assertEqual(check_dir(FIXTURES / "no-such-directory"), (0, []))


class CaptureRefusal(unittest.TestCase):
    """scripts/capture.sh stops before it starts a daemon, a bus or a capture tool. Only stubs are ever reachable.

    Stub marvel, nats-server, nats, director, director-tape-bus and director-mcp sit first on PATH and each
    writes a marker when run, so a harness that starts one before it checks its
    environment leaves a marker even if it then refuses correctly.
    """

    STUBS = ("marvel", "nats-server", "nats", "director", "director-tape-bus", "director-mcp")

    def setUp(self):
        self.assertTrue(SCRIPT.is_file(), "scripts/capture.sh is absent")
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        (self.tmp / "scripts").mkdir()
        shutil.copy(SCRIPT, self.tmp / "scripts" / "capture.sh")
        self.bin = self.tmp / "stubs"
        self.markers = self.tmp / "markers"
        self.bin.mkdir()
        self.markers.mkdir()
        for name in self.STUBS:
            stub = self.bin / name
            stub.write_text(f'#!/bin/sh\necho "$0 $*" >> "{self.markers}/{name}"\nexit 0\n')
            stub.chmod(0o755)

    def run_script(self, *args, extra_env=None):
        env = {"PATH": f"{self.bin}:/usr/bin:/bin", "HOME": str(self.tmp), "TMPDIR": str(self.tmp)}
        env.update(extra_env or {})
        return subprocess.run(["/bin/bash", str(self.tmp / "scripts" / "capture.sh"), *args],
                              cwd=self.tmp, env=env, capture_output=True, text=True, timeout=30)

    def started(self):
        return sorted(p.name for p in self.markers.iterdir())

    def test_it_refuses_with_a_variable_of_each_prefix_set(self):
        # The odd names are ones no harness would hard-code, so only a prefix check catches them.
        for var in ("MARVEL_SOCKET", "DIRECTOR_TEAM", "NATS_URL", "MARVEL_ZZ_PROBE", "DIRECTOR_ZZ_PROBE", "NATS_ZZ_PROBE"):
            with self.subTest(variable=var):
                r = self.run_script("example", extra_env={var: "x"})
                self.assertNotEqual(r.returncode, 0, "it must refuse")
                self.assertIn(var, r.stderr, "it names the variable")
                self.assertFalse((self.tmp / "transcripts").exists(), "it writes nothing")
                self.assertEqual(self.started(), [], "it started nothing before it refused")

    def test_it_refuses_without_a_name(self):
        r = self.run_script()
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse((self.tmp / "transcripts").exists())
        self.assertEqual(self.started(), [])

    def test_it_refuses_a_name_that_is_a_path(self):
        for name in ("../escape", "a/b", ".hidden", "Upper"):
            with self.subTest(name=name):
                r = self.run_script(name)
                self.assertNotEqual(r.returncode, 0)
                self.assertFalse((self.tmp / "transcripts").exists())
                self.assertFalse((self.tmp.parent / "escape.txt").exists())
                self.assertEqual(self.started(), [])

    def test_with_no_fleet_variable_it_reaches_a_stub(self):
        # The positive control: a harness that always refuses would pass every test above.
        r = self.run_script("example")
        self.assertNotIn("MARVEL_", r.stderr)
        self.assertNotEqual(self.started(), [], f"it must get past the check and run a stub: {r.stderr}")


if __name__ == "__main__":
    unittest.main()
