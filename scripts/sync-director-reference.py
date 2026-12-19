#!/usr/bin/env python3
"""Write the director shim page and the command list the page checks read.

Usage: scripts/sync-director-reference.py <path-to-director-checkout>

director commits the shim's reference as docs/shim-reference.md. This script
copies it, unchanged below its title, into src/content/docs/director-shim.md
with a line that names the source path and commit, and writes
director-commands.txt: every `director-mcp <subcommand>` and every tool name
the reference documents, one per line. tests/test_pages.py reads that list, so
a page that shows a command director does not have fails.

director-reference-source.txt records the director commit. Set
DIRECTOR_COMMIT to record a commit other than the checkout's HEAD (for a
source tree exported with git archive). The one edit it makes is to reword one known pointer into another repository's docs; any other such pointer refuses the run. Every check runs before the first
write, so a refused run leaves the tree as it was. Re-running on unchanged
input changes nothing. Standard library only.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
PAGE = SITE / "src" / "content" / "docs" / "director-shim.md"
LIST = SITE / "director-commands.txt"
RECORD = SITE / "director-reference-source.txt"

REPOSITORY = "ArcavenAE/director"
SOURCE = "docs/shim-reference.md"

TITLE = "director-mcp shim reference"
DESCRIPTION = "What the director-mcp shim reads, runs and sends, from its environment, command line, tools, addresses and envelope, as director documents them."


def fail(message):
    print(f"sync-director-reference: {message}", file=sys.stderr)
    sys.exit(1)


def commit_of(checkout):
    forced = os.environ.get("DIRECTOR_COMMIT", "")
    if forced:
        if not re.fullmatch(r"[0-9a-f]{40}", forced):
            fail("DIRECTOR_COMMIT must be a 40-character lowercase hex commit")
        return forced
    r = subprocess.run(
        ["git", "-C", str(checkout), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=30
    )
    sha = r.stdout.strip()
    if r.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40}", sha):
        fail(f"cannot read a commit from {checkout}: set DIRECTOR_COMMIT or pass a git checkout")
    return sha


KNOWN_POINTER = re.compile(r"`[a-z0-9-]+/docs/design/director-envelope-and-adapter-events\.md`")
ANY_POINTER = re.compile(r"`[a-z0-9-]+/docs/[^`]*`")


def public(text):
    """The reference with its one known pointer into another repository's docs reworded.

    The page is published, and the source cites a design note in a repository
    that may be private, by a path of the form <repository>/docs/... . Only the
    one path the source holds today is reworded. Any other pointer of that form
    stops the sync, naming it, so a new one is read by a person first.
    """
    text = KNOWN_POINTER.sub("director's envelope design note", text)
    other = ANY_POINTER.search(text)
    if other:
        fail(f"{SOURCE} points into another repository's docs with {other.group(0)}; read it before the sync rewords it")
    return text


def names(text):
    """The subcommands and tool names the reference documents, sorted."""
    subs = set(re.findall(r"`director-mcp ([a-z][a-z-]*)", text))
    tools = set()
    in_tools = False
    for line in text.splitlines():
        if line.startswith("## "):
            in_tools = line.strip() == "## The eight tools"
        elif in_tools:
            m = re.match(r"### `([a-z][a-z_]*)`", line)
            if m:
                tools.add(m.group(1))
    return sorted(subs), sorted(tools)


def main():
    if len(sys.argv) != 2:
        fail("usage: sync-director-reference.py <path-to-director-checkout>")
    checkout = Path(sys.argv[1])
    src = checkout / SOURCE
    if not src.is_file():
        fail(f"{src} does not exist")
    text = src.read_text()
    lines = text.splitlines()
    if not lines or lines[0].strip() != f"# {TITLE}":
        fail(f"{SOURCE} must start with the title '# {TITLE}'")
    subs, tools = names(text)
    if not subs or not tools:
        fail(f"found {len(subs)} subcommands and {len(tools)} tools in {SOURCE}; the layout may have changed")
    sha = commit_of(checkout)

    body = public("\n".join(lines[1:]).strip("\n"))
    page = (
        "---\n"
        f"title: {TITLE}\n"
        f"description: {DESCRIPTION}\n"
        "---\n\n"
        f"Source: {REPOSITORY}, `{SOURCE}`, at commit `{sha}`.\n\n"
        f"{body}\n"
    )
    listing = (
        f"# director commands and tools, read from {REPOSITORY} {SOURCE} at {sha}\n"
        "# Written by scripts/sync-director-reference.py; do not edit by hand.\n"
        "# director-mcp subcommands\n"
        + "".join(f"{n}\n" for n in subs)
        + "# tools\n"
        + "".join(f"{n}\n" for n in tools)
    )
    record = f"repository: {REPOSITORY}\ncommit: {sha}\npath: {SOURCE}\nsubcommands: {len(subs)}\ntools: {len(tools)}\n"

    PAGE.write_text(page)
    LIST.write_text(listing)
    RECORD.write_text(record)
    print(f"{len(subs)} subcommands and {len(tools)} tools from director {sha[:8]}")


if __name__ == "__main__":
    main()
