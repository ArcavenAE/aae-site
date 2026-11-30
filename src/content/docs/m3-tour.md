---
title: "Read and type into an agent's pane"
description: "Read what a running agent shows on screen, type a line into it, and do the same through tmux, on the marvel simulator."
---

marvel can read what a running agent shows on screen and type a line into it, and so can tmux, because marvel keeps its sessions on a tmux server it starts. This page walks that on the simulator, so it needs no model login. Each step shows what the command printed in the recorded tour.

Before step 1 the tour checks that no `MARVEL_` variable is set, starts its own daemon under a scratch `HOME` and `TMUX_TMPDIR`, and works from an empty `ThreeDoors` directory it makes in scratch; nothing is fetched. To follow along on a machine that already runs marvel, set up a scratch `HOME` and `TMUX_TMPDIR` the same way and unset every `MARVEL_` variable first. A `MARVEL_SOCKET` in the environment outranks the scratch `HOME`, so the steps would act on another daemon. See the [marvel repository](https://github.com/ArcavenAE/marvel) for the tour and its recording.

<video controls preload="none" width="100%" src="/media/marvel/alpha-20261130-001950-536322d/m3.mp4"></video>

If the recording does not play, the steps below show the same commands, with the output of the recorded transcript. The recording is also available as a [GIF](/media/marvel/alpha-20261130-001950-536322d/m3.gif).

## Step 1: Start a session

A session on the simulator, the demo agent, so no model login is needed. See [marvel run](/reference/marvel_run/).

```text
$ marvel run marvel-simulator
session/default/run-1795952895756 created
```

## Step 2: Find its name

List the sessions with only the name column. The name is the address the next steps use. See [marvel get](/reference/marvel_get/).

```text
$ marvel get sessions --columns name
AGENT NAME
run-1795952895756
```

## Step 3: Read its pane

Print what the agent's pane shows right now. See [marvel capture](/reference/marvel_capture/).

```text
$ marvel capture default/run-1795952895756
[agent simulator] starting | workspace=default team=default role= tick=3000ms
[agent simulator] context: 0.4% | tick 1 | 2026-11-29T11:48:19Z
```

## Step 4: Type into it

Send a line and press Enter, then read the pane again. The simulator does not read input, so the line shows in the pane and the agent does not answer it. See [marvel inject](/reference/marvel_inject/), [marvel capture](/reference/marvel_capture/).

```text
$ marvel inject default/run-1795952895756 "note to self, ThreeDoors is a scratch fixture" --enter
injected 45 bytes and Enter into default/run-1795952895756 (socket <scratch-socket>)

$ marvel capture default/run-1795952895756
[agent simulator] starting | workspace=default team=default role= tick=3000ms
[agent simulator] context: 0.4% | tick 1 | 2026-11-29T11:48:19Z
note to self, ThreeDoors is a scratch fixture
[agent simulator] context: 1.8% | tick 2 | 2026-11-29T11:48:22Z
```

## Step 5: Do the same with tmux

marvel runs its sessions on a tmux server of its own, so tmux can read and type into the same pane. The server name comes from `marvel config tmux-server`.

```text
$ tmux -L marvel-9afa59ef capture-pane -p -t %1
[agent simulator] starting | workspace=default team=default role= tick=3000ms
[agent simulator] context: 0.4% | tick 1 | 2026-11-29T11:48:19Z
note to self, ThreeDoors is a scratch fixture
[agent simulator] context: 1.8% | tick 2 | 2026-11-29T11:48:22Z
[agent simulator] context: 2.5% | tick 3 | 2026-11-29T11:48:25Z

$ tmux -L marvel-9afa59ef send-keys -t %1 -l "typed straight into the pane"
$ tmux -L marvel-9afa59ef capture-pane -p -t %1
[agent simulator] starting | workspace=default team=default role= tick=3000ms
[agent simulator] context: 0.4% | tick 1 | 2026-11-29T11:48:19Z
note to self, ThreeDoors is a scratch fixture
[agent simulator] context: 1.8% | tick 2 | 2026-11-29T11:48:22Z
[agent simulator] context: 2.5% | tick 3 | 2026-11-29T11:48:25Z
typed straight into the pane
```

## Exit

These steps leave the session running. `marvel stop --teardown` stops the daemon and deletes every session it recorded, not only the tour's, so run it only against the daemon you started for the tour. See [marvel stop](/reference/marvel_stop/).

```sh
marvel stop --teardown
```

The step output was copied from `docs/media/m3.txt` at marvel commit `536322de`.
