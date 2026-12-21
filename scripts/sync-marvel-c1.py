#!/usr/bin/env python3
"""Write the C1 tour page from marvel's committed tour transcript.

Usage: scripts/sync-marvel-c1.py <path-to-marvel-checkout> [--media-tag TAG]

marvel commits the plain-text transcript of its C1 recording as
docs/media/c1.txt: one "# beat" line, then each command as "$ command"
followed by what it printed. This script copies each beat into
src/content/docs/c1-tour.md as a numbered step, unchanged, adds the section
on what the recording does not show and an Exit section, and embeds the
recording from its fixed R2 key, media/marvel/<tag>/c1.mp4 and c1.gif
(the key scheme of scripts/media.sh). The page reads correctly while that
object is absent.

c1-source.txt records the marvel commit and the media tag. A run with no
--media-tag reuses the recorded one. Set MARVEL_COMMIT to record a commit other
than the checkout's HEAD (for a source tree exported with git archive).

This is a sibling of sync-marvel-e1.py and sync-marvel-m3.py and
shares no code with them, so a change here cannot change another page. Every
check runs before the first write, so a refused run leaves the tree as it was.
Re-running on unchanged input changes nothing. Standard library only.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
PAGE = SITE / "src" / "content" / "docs" / "c1-tour.md"
RECORD = SITE / "c1-source.txt"

REPOSITORY = "ArcavenAE/marvel"
TRANSCRIPT = "docs/media/c1.txt"

# The same rule as scripts/media.sh: the tag becomes part of the object key.
SAFE = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"

TITLE = "Ask an agent a question over director and read the answer"
DESCRIPTION = "Two identities on a scratch bus: one sends a question, the other finds it in an inbox summary, reads it and replies, with the director-mcp shim."

# The beats the page has text for: name -> (step heading, what the step shows).
# The names are the "# beat" lines of docs/media/c1.txt, word for word.
BEATS = {
    "alice asks": (
        "Alice sends the question",
        "Alice sends bob a `REQUEST`. The reply says `accepted for delivery`, and its note says that is not the same as delivered or read.",
    ),
    "bob is away, and the question waits for him": (
        "Bob's inbox summary",
        "Bob's inbox holds one message, from alice, flagged because its performative is `REQUEST`.",
    ),
    "bob reads it": (
        "Bob reads the question",
        "A wait on bob's inbox returns the message with its sender, recipient, performative and text.",
    ),
    "bob answers": (
        "Bob answers",
        "Bob sends alice an `INFORM` with the answer.",
    ),
    "alice reads the answer": (
        "Alice reads the answer",
        "A wait on alice's inbox returns bob's reply.",
    ),
}

# What the recording does not show, one paragraph each.
NOT_SHOWN = [
    "The recording is two shim identities on a scratch bus. It starts no marvel daemon, so it shows no marvel seat, no supervisor and no agent that thinks: alice and bob are names the shim is run as, one call at a time.",
    "Both sends set `cold`, and the reply to the first carries the note \"no consumer filters this subject yet: the message is stored and stays unread until a seat's durable filters it\". The recording shows the question waiting before bob starts, but not a recipient that stays unavailable, a send that is refused or a delivery that fails. [Real failures of director, as its own findings record them](/real-failures-and-fixes/) covers how delivery goes wrong.",
    "The tape runs once, on linux amd64 with pinned tools, so the message ids and timestamps in the steps change on every run, and nothing here says how the bus behaves under load.",
]

# The intro paragraphs and the exit text. {REPOSITORY} is filled in at build time.
INTRO = [
    "An agent that is stuck on a decision can ask another and keep the answer as a stored message. This page walks two identities, alice and bob, doing that over director's bus with the [director-mcp shim](/director-shim/): alice sends a question, bob finds it in his inbox, reads it and replies, and alice reads the reply. Each step shows what the command printed in the recorded tour.",
    "marvel's tape for the recording says to run it on linux amd64, inside a scratch container or VM. It fetches a pinned shim, nats-server and the nats CLI, starts a scratch bus on localhost and runs the shim for each identity in turn. It checks that no `MARVEL_`, `DIRECTOR_` or `NATS_` variable is set and uses a fresh `HOME` and bus directory, so it cannot reach a live bus. It starts no marvel daemon. See the [marvel repository](https://github.com/{REPOSITORY}) for the tour and its recording.",
]

EXIT = [
    "These steps start no marvel daemon, so there is nothing for `marvel stop` to stop. The tape ends by stopping its scratch bus with `director-tape-bus stop`, which the recording does not show. Do not point the shim at a bus you use for real work; the tape refuses to start when a `MARVEL_`, `DIRECTOR_` or `NATS_` variable is set.",
]
EXIT_COMMAND = None


def fail(message):
    sys.exit(f"sync-marvel-c1: {message}")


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
            fail("media tag: none given and none recorded in c1-source.txt")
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
        *[p.replace("{REPOSITORY}", REPOSITORY) for p in INTRO[:1]],
        "",
        *[p.replace("{REPOSITORY}", REPOSITORY) for p in INTRO[1:]],
        "",
        f'<video controls preload="none" width="100%" src="{base}/c1.mp4"></video>',
        "",
        "If the recording does not play, the steps below show the same commands, "
        f"with the output of the recorded transcript. The recording is also available as a [GIF]({base}/c1.gif).",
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
    out += ["## What the recording does not show", ""]
    for paragraph in NOT_SHOWN:
        out += [paragraph, ""]
    out += ["## Exit", ""]
    for paragraph in EXIT:
        out += [paragraph, ""]
    if EXIT_COMMAND:
        out += ["```sh", EXIT_COMMAND, "```", ""]
    out += [
        f"The step output was copied from `{TRANSCRIPT}` at marvel commit "
        f"`{commit[:8]}`.",
    ]
    return "\n".join(out) + "\n"


def main():
    marvel, given_tag = parse_args(sys.argv[1:])
    tag = media_tag(given_tag)
    transcript = marvel.resolve() / "docs" / "media" / "c1.txt"
    if not transcript.is_file():
        fail(f"no c1.txt at {transcript}")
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
