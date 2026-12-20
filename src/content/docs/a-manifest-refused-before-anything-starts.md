---
title: "A manifest refused before anything starts"
description: "marvel checks every role's command before it starts a session, and names each one it cannot find, from a recorded run on a scratch daemon."
---

A team manifest that names a harness the machine does not have should fail before the first seat starts, so half a fleet is never left running. This page reads one recorded run in which marvel refused such a manifest, named each command it could not find, and left no session behind.

Source: ArcavenAE/marvel, `examples/mixed-adapters.toml` and `internal/api/manifest.go` (`ValidateRuntimes`), at commit `6480ccc0b61d2031475d5be1ae59a761ed692e72`, the commit the pinned marvel release was built from. Transcript: `transcripts/manifest-refused.txt` in this repository, captured in CI by workflow run 50570764959 on a scratch marvel daemon, on 2026-12-20. The manifest is [`examples/mixed-adapters.toml`](https://github.com/ArcavenAE/marvel/blob/6480ccc0b61d2031475d5be1ae59a761ed692e72/examples/mixed-adapters.toml) at that commit, unchanged.

## The transcript

The text below is the committed transcript after its three header lines. It ran on a scratch daemon under a scratch home, with no login and no model call. The runner has none of `claude`, `codex` or `opencode` installed. `<scratch-socket>` would stand for the scratch daemon's socket path; the run printed none.

```plaintext
# apply a manifest whose harnesses are not installed on this machine
$ marvel work examples/mixed-adapters.toml
Error: runtime pre-flight failed on 4 role(s):�  team[0=matrix].role[0=analyst-p]: command "claude": not on PATH: exec: "claude": executable file not found in $PATH�  team[0=matrix].role[1=builder-p]: command "codex": not on PATH: exec: "codex": executable file not found in $PATH�  team[0=matrix].role[2=scout-p]: command "opencode": not on PATH: exec: "opencode": executable file not found in $PATH�  team[0=matrix].role[3=analyst-t]: command "claude": not on PATH: exec: "claude": executable file not found in $PATH
Usage:
  marvel work <manifest.toml> [flags]

Flags:
  -h, --help    help for work
      --prune   also remove the teams this file no longer names; marvel plan -f <manifest> --prune previews them

Global Flags:
      --cluster string       named cluster from ~/.marvel/config.yaml
  -i, --identity string      private key file for SSH auth (overrides cluster identity)
      --marvel-home string   marvel's state root, an absolute path (default ~/.marvel); sets $MARVEL_HOME, and the flag wins over the variable
      --socket string        explicit daemon address (overrides --cluster)
exit: 1

# nothing was started
$ marvel get sessions
WORKSPACE  TEAM  ROLE  GEN  AGENT NAME  STATE  HEALTH  CTX%  ACTIVE%  LAST-ACTIVE  AGE  LLM
exit: 0
```

## What it shows

The manifest has four roles. Two run `claude`, one runs `codex` and one runs `opencode`. `marvel work` checks each role's command before it applies anything, and the error counts the roles it refused: `runtime pre-flight failed on 4 role(s)`. Each entry names the team, the role, the command and why: `exec: "claude": executable file not found in $PATH`. The four entries name `claude` twice, then `codex` and `opencode`, so every missing command appears in one error and not one at a time. The comment on `ValidateRuntimes` in the source says the same: it returns an aggregated error that lists every missing binary.

Marvel at this commit prints the four entries on one line, separated by a replacement character. The transcript is committed as the run printed it, so the replacement characters are in the quote above. After the error comes marvel's usage text for `marvel work`, and the command exits with status 1.

The second command, `marvel get sessions`, prints its header row and no session rows. The daemon was new, so no session existed before the refusal, and none exists after it.

## What it does not show

The run does not show a manifest with one missing command. All four were missing, because the runner has no harness installed. It does not show a refusal on a live fleet, a manifest that applies, or what happens to a role whose command is found but fails at its first call; the check looks for the command on the path and does not run it.
