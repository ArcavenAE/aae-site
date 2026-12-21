---
title: "Replace a killed worker and type into a scribe"
description: "Declare a team of two workers and a scribe, kill a worker and see marvel replace it, then read and type into the scribe's pane, on the simulator."
---

A team has to be whole when you come back to it. This page walks marvel bringing up a team of two workers and a scribe, replacing a worker that is killed, and then reading and typing into the scribe's pane. It runs on the marvel simulator, so it needs no model login. Each step shows what the command printed in the recorded tour.

marvel's tape for the recording starts its own daemon under a scratch `HOME` and tmux directory, after checking that no `MARVEL_` variable is set; that setup is not shown. To follow along on a machine that already runs marvel, set up a scratch `HOME` and `TMUX_TMPDIR` the same way and unset every `MARVEL_` variable first. A `MARVEL_SOCKET` in the environment outranks the scratch `HOME`, so the steps would act on another daemon. See the [marvel repository](https://github.com/ArcavenAE/marvel) for the tour and its recording.

<video controls preload="none" width="100%" src="/media/marvel/alpha-20261220-040405-887d3b5/e2.mp4"></video>

If the recording does not play, the steps below show the same commands, with the output of the recorded transcript. The recording is also available as a [GIF](/media/marvel/alpha-20261220-040405-887d3b5/e2.gif).

## Step 1: Apply the team manifest

One team, `crew`, in a workspace named `away`. marvel makes it true and prints `workspace/away ready`. See [marvel work](/reference/marvel_work/).

```text
$ marvel work examples/e2.toml
workspace/away ready
```

## Step 2: List the sessions

Three sessions, all running: the scribe and two workers. See [marvel get](/reference/marvel_get/).

```text
$ marvel get sessions
WORKSPACE  TEAM  ROLE    GEN  AGENT NAME        STATE    HEALTH   CTX%  ACTIVE%  LAST-ACTIVE  AGE  LLM
away       crew  scribe  1    crew-scribe-g1-0  running  alive    -     -        -            9s   -
away       crew  worker  1    crew-worker-g1-0  running  healthy  9%    -        0s*          10s  -
away       crew  worker  1    crew-worker-g1-1  running  healthy  9%    -        0s*          9s   -
```

## Step 3: Kill a worker

Kill `crew-worker-g1-0`. The team replaces it. See [marvel kill](/reference/marvel_kill/).

```text
$ marvel kill away/crew-worker-g1-0
session/away/crew-worker-g1-0 killed
```

## Step 4: List the sessions again

`crew-worker-g1-0` is gone. A new worker, `crew-worker-g1-2`, is running and nine seconds old. See [marvel get](/reference/marvel_get/).

```text
$ marvel get sessions
WORKSPACE  TEAM  ROLE    GEN  AGENT NAME        STATE    HEALTH   CTX%  ACTIVE%  LAST-ACTIVE  AGE  LLM
away       crew  scribe  1    crew-scribe-g1-0  running  alive    -     -        -            20s  -
away       crew  worker  1    crew-worker-g1-1  running  healthy  20%   -        0s*          20s  -
away       crew  worker  1    crew-worker-g1-2  running  healthy  9%    -        0s*          9s   -
```

## Step 5: Read the scribe's pane

Nothing has been typed into the scribe yet, so the pane reads empty. See [marvel capture](/reference/marvel_capture/).

```text
$ marvel capture away/crew-scribe-g1-0
```

## Step 6: Type into the scribe

Type a line and Enter into the scribe's pane. See [marvel inject](/reference/marvel_inject/).

```text
$ marvel inject away/crew-scribe-g1-0 'back from lunch' --key Enter
injected 15 bytes and Enter into away/crew-scribe-g1-0
```

## Step 7: Read the pane again

The pane holds the typed line twice. The scribe runs `/bin/cat`, which prints back each line it receives. See [marvel capture](/reference/marvel_capture/).

```text
$ marvel capture away/crew-scribe-g1-0
back from lunch
back from lunch
```

## What the recording does not show

The kill here is marvel's own command, which the demo runbook treats as an operator-initiated delete with a prompt replacement. A pane that vanishes on its own is a crash, and marvel waits out a backoff before it replaces the session; [Recover a session that died while nobody watched](/recover-a-lost-fleet/) covers that case.

The two workers run `marvel-simulator` and the scribe runs `/bin/cat`, so the recording shows no agent doing work and no model call. The manifest, `examples/e2.toml`, is applied on screen but its text is not, so the recording does not show why the team has two workers and one scribe.

The tape lists the sessions once after the kill, ten seconds later, so it does not show how long a replacement takes or whether the team stays whole afterwards. It runs one kill, once.

## Exit

These steps leave the team running. `marvel stop --teardown` stops the daemon and deletes every session it recorded, not only the tour's, so run it only against the daemon you started for the tour. See [marvel stop](/reference/marvel_stop/).

```sh
marvel stop --teardown
```

The step output was copied from `docs/media/e2.txt` at marvel commit `887d3b59`.
