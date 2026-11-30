#!/usr/bin/env python3
"""Write the E1 step-through page from marvel's committed tour transcript.

Usage: scripts/sync-marvel-e1.py <path-to-marvel-checkout> [--media-tag TAG]

marvel commits the plain-text transcript of its E1 recording as
docs/media/e1.txt: one "# beat" line, then each command as "$ command"
followed by what it printed. This script copies each beat into
src/content/docs/e1-tour.md as a numbered step, unchanged, adds an Exit
section, and embeds the recording from its fixed R2 key,
media/marvel/<tag>/e1.mp4 and e1.gif (the key scheme of scripts/media.sh).
The page reads correctly while that object is absent.

e1-source.txt records the marvel commit and the media tag. A run with no
--media-tag reuses the recorded one. Set MARVEL_COMMIT to record a commit other
than the checkout's HEAD (for a source tree exported with git archive).

Every check runs before the first write, so a refused run leaves the tree as
it was. Re-running on unchanged input changes nothing. Standard library only.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
PAGE = SITE / "src" / "content" / "docs" / "e1-tour.md"
RECORD = SITE / "e1-source.txt"

REPOSITORY = "ArcavenAE/marvel"
TRANSCRIPT = "docs/media/e1.txt"

# The same rule as scripts/media.sh: the tag becomes part of the object key.
SAFE = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"

TITLE = "marvel in two minutes"
DESCRIPTION = (
    "Read the output of marvel's core commands on the simulator, "
    "from listing sessions to printing the command that opens a pane."
)

# The beats the page has text for: name -> (step heading, what the step shows).
BEATS = {
    "get sessions": (
        "List the sessions",
        "The manifest declared a team and marvel made it true: one supervisor and "
        "three workers, all running.",
    ),
    "watch": (
        "Watch them",
        "The same table, refreshed every two seconds. The block above it names the "
        "cluster and the bus the view reads, and a narrow terminal hides columns.",
    ),
    "run": (
        "Start a one-off session",
        "A session outside the team, on the simulator.",
    ),
    "attach": (
        "Open its pane",
        "Find the desk of the new session, then print the command that attaches to "
        "that pane.",
    ),
}


def fail(message):
    sys.exit(f"sync-marvel-e1: {message}")


def parse_args(argv):
    marvel = None
    tag = None
    args = list(argv)
    while args:
        arg = args.pop(0)
        if arg == "--media-tag":
            if not args:
                fail("media tag: --media-tag needs a value")
            tag = args.pop(0)
        elif marvel is None and not arg.startswith("-"):
            marvel = Path(arg)
        else:
            sys.exit(__doc__)
    if marvel is None:
        sys.exit(__doc__)
    return marvel, tag


def read_record():
    if not RECORD.exists():
        return {}
    return dict(
        line.split(": ", 1) for line in RECORD.read_text().splitlines() if ": " in line
    )


def media_tag(given):
    tag = given
    if tag is None:
        tag = read_record().get("media_tag")
        if tag is None:
            fail("media tag: none given and none recorded in e1-source.txt")
    if not re.match(SAFE, tag):
        fail(f"media tag {tag!r} is outside the rule: letters, digits, '.', '_' and '-'")
    return tag


def marvel_commit(marvel):
    commit = os.environ.get("MARVEL_COMMIT")
    if not commit:
        try:
            commit = subprocess.run(
                ["git", "-C", str(marvel), "rev-parse", "HEAD"],
                check=True, capture_output=True, text=True,
            ).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            fail(f"no commit to record: {marvel} has no git HEAD and MARVEL_COMMIT is not set")
    if not re.match(r"^[0-9a-f]{40}$", commit):
        fail(f"commit {commit!r} is not a 40-character hex sha")
    return commit


def parse_transcript(text):
    """Split the transcript into (beat, lines) pairs, in order."""
    beats = []
    previous_blank = True
    for line in text.splitlines():
        if previous_blank and line.startswith("# "):
            beats.append((line[2:].strip(), []))
        elif beats:
            beats[-1][1].append(line)
        elif line.strip():
            fail(f"{TRANSCRIPT}: text before the first '# beat' line")
        previous_blank = not line.strip()
    if not beats:
        fail(f"{TRANSCRIPT}: no beats")
    return [(name, "\n".join(lines).rstrip("\n")) for name, lines in beats]


def fence_for(text):
    longest = max((len(m) for m in re.findall(r"`+", text)), default=0)
    return "`" * max(3, longest + 1)


def reference_links(body):
    """One link per marvel command a beat types, in the order it types them."""
    stems = []
    for line in body.splitlines():
        match = re.match(r"^\$ marvel ([a-z][a-z0-9-]*)", line)
        if match and match.group(1) not in [s for s, _ in stems]:
            stems.append((match.group(1), f"marvel {match.group(1)}"))
    return ", ".join(f"[{label}](/reference/marvel_{stem}/)" for stem, label in stems)


def build_page(beats, commit, tag):
    for name, _ in beats:
        if name not in BEATS:
            fail(f"{TRANSCRIPT}: the beat {name!r} has no text on this page; add it to BEATS")

    base = f"/media/marvel/{tag}"
    out = [
        "---",
        f"title: {json.dumps(TITLE)}",
        f"description: {json.dumps(DESCRIPTION)}",
        "---",
        "",
        "The core of marvel is a loop: declare a team, let marvel make it true, then "
        "look at what it made. This page walks that loop on the simulator, so it needs "
        "no model login. Each step shows what the command printed in the recorded tour.",
        "",
        "Before step 1 the tour starts its own daemon under a scratch `HOME` and "
        "`TMUX_TMPDIR`, with no `MARVEL_` variable set, and runs `marvel work "
        "examples/tour.toml` from a marvel source checkout. To follow along on a "
        "machine that already runs marvel, set up a scratch `HOME` and `TMUX_TMPDIR` "
        "the same way and unset every `MARVEL_` variable first, as the tour's "
        "recording does. A `MARVEL_SOCKET` in the environment outranks the scratch "
        "`HOME`, so the steps would act on another daemon. See the "
        f"[marvel repository](https://github.com/{REPOSITORY}) for the tour and its "
        "recording.",
        "",
        f'<video controls preload="none" width="100%" src="{base}/e1.mp4"></video>',
        "",
        "If the recording does not play, the steps below show the same commands, "
        f"with the output of the recorded transcript. The recording is also available as a [GIF]({base}/e1.gif).",
        "",
    ]
    for number, (name, body) in enumerate(beats, start=1):
        heading, shows = BEATS[name]
        fence = fence_for(body)
        out += [
            f"## Step {number}: {heading}",
            "",
            f"{shows} See {reference_links(body)}.",
            "",
            f"{fence}text",
            body,
            fence,
            "",
        ]
    out += [
        "## Exit",
        "",
        "These steps leave the team running. `marvel stop --teardown` stops the "
        "daemon and deletes every session it recorded, not only the tour's, so run it "
        "only against the daemon you started for the tour. See "
        "[marvel stop](/reference/marvel_stop/).",
        "",
        "```sh",
        "marvel stop --teardown",
        "```",
        "",
        f"The step output was copied from `{TRANSCRIPT}` at marvel commit "
        f"`{commit[:8]}`.",
    ]
    return "\n".join(out) + "\n"


def main():
    marvel, given_tag = parse_args(sys.argv[1:])
    tag = media_tag(given_tag)
    transcript = marvel.resolve() / "docs" / "media" / "e1.txt"
    if not transcript.is_file():
        fail(f"no e1.txt at {transcript}")
    commit = marvel_commit(marvel.resolve())
    page = build_page(parse_transcript(transcript.read_text()), commit, tag)
    record = (
        f"repository: {REPOSITORY}\n"
        f"commit: {commit}\n"
        f"path: {TRANSCRIPT}\n"
        f"media_tag: {tag}\n"
    )
    PAGE.parent.mkdir(parents=True, exist_ok=True)
    PAGE.write_text(page)
    RECORD.write_text(record)
    print(f"wrote {PAGE.relative_to(SITE)} and {RECORD.name} from marvel {commit[:8]}")


if __name__ == "__main__":
    main()
