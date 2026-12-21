---
title: Keep a team running while you are away
description: A worker is killed, the team replaces it, and the operator reads and types into a scribe's pane, from marvel's recorded e2 transcript on the simulator.
---

A crash at 3 a.m. matters only if the team is still whole when you look. This page reads marvel's recorded transcript of one team losing a worker and replacing it, with no model login, so you can see what the commands print before you trust them.

Source: ArcavenAE/marvel, `docs/media/e2.tape` and `docs/media/e2.txt`, at commit `6480ccc0b61d2031475d5be1ae59a761ed692e72`. The text below is `e2.txt` as committed there.

The tape starts a real daemon under a scratch home and tmux directory, two simulator workers and a scribe that echoes what is typed into it. It stops before starting anything if a `MARVEL_` variable is set, so it cannot reach another daemon. marvel's own test fails if the tape and the transcript differ. [Replace a killed worker and type into a scribe](/e2-tour/) shows the same tape as a recording.

## The transcript

```text
# work
$ marvel work examples/e2.toml
workspace/away ready

# sessions, team up
$ marvel get sessions
WORKSPACE  TEAM  ROLE    GEN  AGENT NAME        STATE    HEALTH   CTX%  ACTIVE%  LAST-ACTIVE  AGE  LLM
away       crew  scribe  1    crew-scribe-g1-0  running  alive    -     -        -            9s   -
away       crew  worker  1    crew-worker-g1-0  running  healthy  9%    -        0s*          10s  -
away       crew  worker  1    crew-worker-g1-1  running  healthy  9%    -        0s*          9s   -

# kill a worker
$ marvel kill away/crew-worker-g1-0
session/away/crew-worker-g1-0 killed

# sessions, worker replaced
$ marvel get sessions
WORKSPACE  TEAM  ROLE    GEN  AGENT NAME        STATE    HEALTH   CTX%  ACTIVE%  LAST-ACTIVE  AGE  LLM
away       crew  scribe  1    crew-scribe-g1-0  running  alive    -     -        -            20s  -
away       crew  worker  1    crew-worker-g1-1  running  healthy  20%   -        0s*          20s  -
away       crew  worker  1    crew-worker-g1-2  running  healthy  9%    -        0s*          9s   -

# read the scribe
$ marvel capture away/crew-scribe-g1-0

# type into the scribe
$ marvel inject away/crew-scribe-g1-0 'back from lunch' --key Enter
injected 15 bytes and Enter into away/crew-scribe-g1-0

# read the scribe again
$ marvel capture away/crew-scribe-g1-0
back from lunch
back from lunch
```

## What it shows

The manifest declares one scribe and two workers, and `marvel work` makes that true. After `crew-worker-g1-0` is killed, the second listing has `crew-worker-g1-1` and a new `crew-worker-g1-2`, nine seconds old. The team is back at two workers without anyone retyping the manifest. See [marvel kill](/reference/marvel_kill/).

`marvel capture` reads a pane and `marvel inject` types into it. The first capture is empty, and after the inject the pane holds the typed line, which the scribe echoes, so it prints twice. See [marvel capture](/reference/marvel_capture/) and [marvel inject](/reference/marvel_inject/).

## Watch the pane commands

The recording below does the capture and inject steps on the simulator. [Read and type into an agent's pane](/m3-tour/) shows the output of each step, and adds the same two reads and writes done through tmux.

<video controls preload="none" width="100%" src="/media/marvel/alpha-20261130-043244-98aeef4/m3.mp4"></video>

The kill and the replacement are also recorded, on macOS, in [Keep a Mac awake with a session marvel runs](/c3-tour/).

## What it does not show

The kill here is marvel's own command, which the demo runbook treats as an operator-initiated delete with a prompt replacement. A pane that vanishes on its own is a crash, and marvel waits out a backoff before it replaces the session. [Recover a session that died while nobody watched](/recover-a-lost-fleet/) covers that case. The transcript has no step that reaps stray tmux state.
