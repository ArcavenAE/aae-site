#!/usr/bin/env python3
"""Write the C3 tour page from marvel's committed tour transcript.

Usage: scripts/sync-marvel-c3.py <path-to-marvel-checkout> [--media-tag TAG]

marvel commits the plain-text transcript of its C3 recording as
docs/media/c3.txt: one "# beat" line, then each command as "$ command"
followed by what it printed. This script copies each beat into
src/content/docs/c3-tour.md as a numbered step, unchanged, adds an Exit
section, and embeds the recording from its fixed R2 key,
media/marvel/<tag>/c3.mp4 and c3.gif (the key scheme of scripts/media.sh).
The page reads correctly while that object is absent.

c3-source.txt records the marvel commit and the media tag. A run with no
--media-tag reuses the recorded one. Set MARVEL_COMMIT to record a commit other
than the checkout's HEAD (for a source tree exported with git archive).

This is a sibling of scripts/sync-marvel-e1.py and scripts/sync-marvel-m3.py and
shares no code with them, so a change here cannot change the E1 or M3 page. Every check runs before the first
write, so a refused run leaves the tree as it was. Re-running on unchanged
input changes nothing. Standard library only.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
PAGE = SITE / "src" / "content" / "docs" / "c3-tour.md"
RECORD = SITE / "c3-source.txt"

REPOSITORY = "ArcavenAE/marvel"
TRANSCRIPT = "docs/media/c3.txt"

# The same rule as scripts/media.sh: the tag becomes part of the object key.
SAFE = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"

TITLE = "Keep a Mac awake with a session marvel runs"
DESCRIPTION = (
    "Run a caffeinate session under marvel, read what pmset reports about power "
    "assertions through a kill, a suspend and a scale to zero, on macOS."
)

# The beats the page has text for: name -> (step heading, what the step shows).
# The names are the "# beat" lines of docs/media/c3.txt, word for word.
BEATS = {
    "apply": (
        "Apply the keepawake manifest",
        "One team with one role, `caffeinate`, which runs `/usr/bin/caffeinate`.",
    ),
    "sessions, session up": (
        "List the session",
        "The session is running.",
    ),
    "assertions, session up": (
        "Read the power assertions",
        "`pmset -g assertions` lists what holds the Mac awake. With the session up, "
        "`caffeinate` holds two assertions and `PreventSystemSleep` reads 1.",
    ),
    "end the session by hand (the role restarts it)": (
        "End the session by hand",
        "Kill the session. The role restarts it.",
    ),
    "sessions after ending the session": (
        "List the session again",
        "The session is running again, with a short age.",
    ),
    "assertions after ending the session": (
        "Read the assertions again",
        "The assertions are held again, by a new `caffeinate` process.",
    ),
    "suspend": (
        "Suspend the cluster",
        "Freeze the seat processes of the cluster.",
    ),
    "assertions while suspended": (
        "Read the assertions while suspended",
        "The `caffeinate` assertions are still listed while the cluster is suspended.",
    ),
    "resume": (
        "Resume the cluster",
        "Thaw the seat processes.",
    ),
    "sessions after the resume": (
        "List the session after the resume",
        "The session is running.",
    ),
    "let the Mac sleep: scale the role to 0 (marvel first gives the seat a handoff "
    "window, about five minutes)": (
        "Scale the role to zero",
        "Scale the role to 0 replicas so the Mac may sleep. marvel first gives the "
        "seat a handoff window of about five minutes.",
    ),
    "assertions after the scale to 0": (
        "Read the assertions after the scale",
        "The `caffeinate` assertions are gone from the list and `PreventSystemSleep` "
        "reads 0. Other processes on the Mac may still hold assertions of their own.",
    ),
}


def fail(message):
    sys.exit(f"sync-marvel-c3: {message}")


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
            fail("media tag: none given and none recorded in c3-source.txt")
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
        if match and match.group(1) not in stems:
            stems.append(match.group(1))
    return ", ".join(f"[marvel {stem}](/reference/marvel_{stem}/)" for stem in stems)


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
        "A Mac stays awake while something holds a power assertion. This page walks "
        "marvel running that something, a `caffeinate` session, and what `pmset` "
        "reports about it through a kill, a suspend and a scale to zero. It needs "
        "macOS, because it runs the real `/usr/bin/caffeinate` and reads `pmset`, "
        "which is only ever asked for its assertions. Each step shows what the "
        "command printed in the recorded tour.",
        "",
        "marvel's tape for the recording says to run it on a Mac inside a scratch "
        "account or VM. Before step 1 it checks that no `MARVEL_` variable is set "
        "and starts its own daemon under a scratch `HOME` and `TMUX_TMPDIR`. The "
        "session holds the Mac awake until you scale the role to 0, so follow along "
        "only where that is acceptable, and unset every `MARVEL_` variable first. A "
        "`MARVEL_SOCKET` in the environment outranks the scratch `HOME`, so the "
        "steps would act on another daemon. See the "
        f"[marvel repository](https://github.com/{REPOSITORY}) for the tour and its "
        "recording.",
        "",
        f'<video controls preload="none" width="100%" src="{base}/c3.mp4"></video>',
        "",
        "If the recording does not play, the steps below show the same commands, "
        f"with the output of the recorded transcript. The recording is also available as a [GIF]({base}/c3.gif).",
        "",
    ]
    for number, (name, body) in enumerate(beats, start=1):
        heading, shows = BEATS[name]
        links = reference_links(body)
        sentence = f"{shows} See {links}." if links else shows
        fence = fence_for(body)
        out += [
            f"## Step {number}: {heading}",
            "",
            sentence,
            "",
            f"{fence}text",
            body,
            fence,
            "",
        ]
    out += [
        "## Exit",
        "",
        "These steps end with the role at 0 replicas. `marvel stop --teardown` stops the "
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
    transcript = marvel.resolve() / "docs" / "media" / "c3.txt"
    if not transcript.is_file():
        fail(f"no c3.txt at {transcript}")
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
