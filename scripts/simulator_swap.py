#!/usr/bin/env python3
"""Make the scratch copy of a marvel manifest that the supervises capture runs.

The example manifests run a real harness, which a CI runner does not have, so
the copy names the marvel simulator instead. Only two kinds of line change: the
`image` line and the `command` line of a role's runtime table. Every other line,
and the number of lines, stays as it was, so the page can say exactly what
changed.

    python3 -I scripts/simulator_swap.py <manifest> > <copy>

Standard library only.
"""

import re
import sys

IMAGE = 'image = "simulator"'
COMMAND = 'command = "../bin/simulator"'
TABLE = re.compile(r"^\s*\[(\[)?([^\]]+)\](\])?\s*$")
KEY = re.compile(r"^(\s*)(image|command)\s*=")


def swap(text):
    """The manifest text with each runtime table's image and command naming the simulator."""
    out = []
    in_runtime = False
    for line in text.split("\n"):
        table = TABLE.match(line)
        if table:
            in_runtime = table.group(2).strip() == "team.role.runtime"
        elif in_runtime:
            key = KEY.match(line)
            if key:
                line = key.group(1) + (IMAGE if key.group(2) == "image" else COMMAND)
        out.append(line)
    return "\n".join(out)


def main(argv):
    if len(argv) != 2:
        sys.stderr.write("usage: simulator_swap.py <manifest>\n")
        return 2
    with open(argv[1], encoding="utf-8") as f:
        sys.stdout.write(swap(f.read()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
