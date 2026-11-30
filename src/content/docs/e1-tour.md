---
title: "marvel in two minutes"
description: "Read the output of marvel's core commands on the simulator, from listing sessions to printing the command that opens a pane."
---

The core of marvel is a loop: declare a team, let marvel make it true, then look at what it made. This page walks that loop on the simulator, so it needs no model login. Each step shows what the command printed in the recorded tour.

Before step 1 the tour starts its own daemon under a scratch `HOME` and `TMUX_TMPDIR`, with no `MARVEL_` variable set, and runs `marvel work examples/tour.toml` from a marvel source checkout. To follow along on a machine that already runs marvel, set up a scratch `HOME` and `TMUX_TMPDIR` the same way and unset every `MARVEL_` variable first, as the tour's recording does. A `MARVEL_SOCKET` in the environment outranks the scratch `HOME`, so the steps would act on another daemon. See the [marvel repository](https://github.com/ArcavenAE/marvel) for the tour and its recording.

<video controls preload="none" width="100%" src="/media/marvel/alpha-20261129-085748-b5560a7/e1.mp4"></video>

If the recording does not play, the steps below show the same commands, with the output of the recorded transcript. The recording is also available as a [GIF](/media/marvel/alpha-20261129-085748-b5560a7/e1.gif).

## Step 1: List the sessions

The manifest declared a team and marvel made it true: one supervisor and three workers, all running. See [marvel get](/reference/marvel_get/).

```text
$ marvel get sessions
WORKSPACE  TEAM  ROLE        GEN  AGENT NAME            STATE    HEALTH   CTX%  ACTIVE%  LAST-ACTIVE  AGE  LLM
demo       crew  supervisor  1    crew-supervisor-g1-0  running  healthy  6%    -        1s*          9s   -
demo       crew  worker      1    crew-worker-g1-0      running  healthy  11%   -        0s*          10s  -
demo       crew  worker      1    crew-worker-g1-1      running  healthy  9%    -        0s*          9s   -
demo       crew  worker      1    crew-worker-g1-2      running  healthy  12%   -        0s*          9s   -
```

## Step 2: Watch them

The same table, refreshed every two seconds. The block above it names the cluster and the bus the view reads, and a narrow terminal hides columns. See [marvel get](/reference/marvel_get/).

```text
$ marvel get sessions -w
marvel get sessions    14:31:55    (every 2s)
sort: workspace, name asc    ?:help  q:quit

cluster  local (rung: flag, <scratch-socket>)
mrvl://  off
bus      none
* reported by statusline or heartbeat, not token flow
totals   4 sessions   TOUT -   RATE -

AGENT NAME            STATE    HEALTH   CTX%  LAST-ACTIVE  LLM  TOUT  RATE
crew-supervisor-g1-0  running  healthy  8%    1s*          -    -     -
crew-worker-g1-0      running  healthy  15%   0s*          -    -     -
crew-worker-g1-1      running  healthy  12%   0s*          -    -     -
crew-worker-g1-2      running  healthy  15%   0s*          -    -     -
11 columns hidden at this width
```

## Step 3: Start a one-off session

A session outside the team, on the simulator. See [marvel run](/reference/marvel_run/).

```text
$ marvel run marvel-simulator
session/default/run-1795897915856 created
```

## Step 4: Open its pane

Find the desk of the new session, then print the command that attaches to that pane. See [marvel get](/reference/marvel_get/), [marvel attach](/reference/marvel_attach/).

```text
$ marvel get sessions --columns name,desk
AGENT NAME            DESK
run-1795897915856     6
crew-supervisor-g1-0  4
crew-worker-g1-0      1
crew-worker-g1-1      2
crew-worker-g1-2      3
$ marvel attach --print 6
tmux -L marvel-8ddd04f0 attach -t %6
```

## Exit

These steps leave the team running. `marvel stop --teardown` stops the daemon and deletes every session it recorded, not only the tour's, so run it only against the daemon you started for the tour. See [marvel stop](/reference/marvel_stop/).

```sh
marvel stop --teardown
```

The step output was copied from `docs/media/e1.txt` at marvel commit `b5560a79`.
