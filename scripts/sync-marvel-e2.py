#!/usr/bin/env python3
"""Write the E2 tour page from marvel's committed tour transcript.

Usage: scripts/sync-marvel-e2.py <path-to-marvel-checkout> [--media-tag TAG]

marvel commits the plain-text transcript of its E2 recording as
docs/media/e2.txt: one "# beat" line, then each command as "$ command"
followed by what it printed. This script copies each beat into
src/content/docs/e2-tour.md as a numbered step, unchanged, adds the section
on what the recording does not show and an Exit section, and embeds the
recording from its fixed R2 key, media/marvel/<tag>/e2.mp4 and e2.gif
(the key scheme of scripts/media.sh). The page reads correctly while that
object is absent.

e2-source.txt records the marvel commit and the media tag. A run with no
--media-tag reuses the recorded one. Set MARVEL_COMMIT to record a commit other
than the checkout's HEAD (for a source tree exported with git archive).

This is a sibling of sync-marvel-c1.py, sync-marvel-e1.py and sync-marvel-m3.py and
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
PAGE = SITE / "src" / "content" / "docs" / "e2-tour.md"
RECORD = SITE / "e2-source.txt"

REPOSITORY = "ArcavenAE/marvel"
TRANSCRIPT = "docs/media/e2.txt"

# The same rule as scripts/media.sh: the tag becomes part of the object key.
SAFE = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"

TITLE = "Replace a killed worker and type into a scribe"
DESCRIPTION = "Declare a team of two workers and a scribe, kill a worker and see marvel replace it, then read and type into the scribe's pane, on the simulator."

# The beats the page has text for: name -> (step heading, what the step shows).
# The names are the "# beat" lines of docs/media/e2.txt, word for word.
BEATS = {
    "work": (
        "Apply the team manifest",
        "One team, `crew`, in a workspace named `away`. marvel makes it true and prints `workspace/away ready`.",
    ),
    "sessions, team up": (
        "List the sessions",
        "Three sessions, all running: the scribe and two workers.",
    ),
    "kill a worker": (
        "Kill a worker",
        "Kill `crew-worker-g1-0`. The team replaces it.",
    ),
    "sessions, worker replaced": (
        "List the sessions again",
        "`crew-worker-g1-0` is gone. A new worker, `crew-worker-g1-2`, is running and nine seconds old.",
    ),
    "read the scribe": (
        "Read the scribe's pane",
        "Nothing has been typed into the scribe yet, so the pane reads empty.",
    ),
    "type into the scribe": (
        "Type into the scribe",
        "Type a line and Enter into the scribe's pane.",
    ),
    "read the scribe again": (
        "Read the pane again",
        "The pane holds the typed line twice. The scribe runs `/bin/cat`, which prints back each line it receives.",
    ),
}

# What the recording does not show, one paragraph each.
NOT_SHOWN = [
    "The kill here is marvel's own command, which the demo runbook treats as an operator-initiated delete with a prompt replacement. A pane that vanishes on its own is a crash, and marvel waits out a backoff before it replaces the session; [Recover a session that died while nobody watched](/recover-a-lost-fleet/) covers that case.",
    "The two workers run `marvel-simulator` and the scribe runs `/bin/cat`, so the recording shows no agent doing work and no model call. The manifest, `examples/e2.toml`, is applied on screen but its text is not, so the recording does not show why the team has two workers and one scribe.",
    "The tape lists the sessions once after the kill, ten seconds later, so it does not show how long a replacement takes or whether the team stays whole afterwards. It runs one kill, once.",
]

# The intro paragraphs and the exit text. {REPOSITORY} is filled in at build time.
INTRO = [
    "A team has to be whole when you come back to it. This page walks marvel bringing up a team of two workers and a scribe, replacing a worker that is killed, and then reading and typing into the scribe's pane. It runs on the marvel simulator, so it needs no model login. Each step shows what the command printed in the recorded tour.",
    "marvel's tape for the recording starts its own daemon under a scratch `HOME` and tmux directory, after checking that no `MARVEL_` variable is set; that setup is not shown. To follow along on a machine that already runs marvel, set up a scratch `HOME` and `TMUX_TMPDIR` the same way and unset every `MARVEL_` variable first. A `MARVEL_SOCKET` in the environment outranks the scratch `HOME`, so the steps would act on another daemon. See the [marvel repository](https://github.com/{REPOSITORY}) for the tour and its recording.",
]

EXIT = [
    "These steps leave the team running. `marvel stop --teardown` stops the daemon and deletes every session it recorded, not only the tour's, so run it only against the daemon you started for the tour. See [marvel stop](/reference/marvel_stop/).",
]
EXIT_COMMAND = "marvel stop --teardown"


def fail(message):
    sys.exit(f"sync-marvel-e2: {message}")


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
            fail("media tag: none given and none recorded in e2-source.txt")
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
        f'<video controls preload="none" width="100%" src="{base}/e2.mp4"></video>',
        "",
        "If the recording does not play, the steps below show the same commands, "
        f"with the output of the recorded transcript. The recording is also available as a [GIF]({base}/e2.gif).",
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
    transcript = marvel.resolve() / "docs" / "media" / "e2.txt"
    if not transcript.is_file():
        fail(f"no e2.txt at {transcript}")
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
