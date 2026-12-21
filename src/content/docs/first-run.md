---
title: First run, from install to a running team
description: The four stages of marvel's first-run guide, each with one proof command, and which of them the guide says it has run end to end.
---

A new user needs to know where to start and when to stop. marvel's first-run guide splits the way in into four stages, each optional and each ending in one proof command, so you can stop at the first stage that does what you need. This page follows it and keeps its statements about what has and has not been run.

Source: ArcavenAE/marvel, `docs/first-run.md` and `docs/media/tour.tape`, at commit `6480ccc0b61d2031475d5be1ae59a761ed692e72`.

Every stage needs marvel installed and tmux 3.5 or later. The guide says that below 3.5, tmux can lose a finished pane's exit status, so a run that exits 0 is stored as crashed (marvel#424). `marvel doctor` reads the host, prints one line per check with a fix line under each failure, and writes nothing. See [marvel doctor](/reference/marvel_doctor/).

## Stage 0: marvel alone, no model

You need marvel and tmux. Nothing else, and no login.

```sh
marvel daemon &
marvel example demo > demo.toml
marvel work demo.toml
marvel get sessions
```

The demo is two shell loops in two tmux panes. The proof is that `marvel get sessions` lists both seats as `running`. Clean up with `marvel stop --teardown`.

## Watch the sessions on the simulator

The recording below is not stage 0, which is `demo.toml` with two shell loops. It is the core-loop simulator tour: `examples/tour.toml` with one supervisor and three workers, applied off screen, then a separate one-off session. It shows `marvel get sessions`, `marvel get sessions -w`, `marvel run marvel-simulator` and `marvel attach --print`.

<video controls preload="none" width="100%" src="/media/marvel/alpha-20261129-085748-b5560a7/e1.mp4"></video>

## The tour

After stage 0 the guide points to marvel's tour, which runs the simulator that ships beside marvel: kill a session, scale a role, shift a team, with no model. The tour tape records those beats as `marvel kill`, `marvel scale`, `marvel shift` and `marvel events`, followed by a one-off `marvel run claude` that needs the claude CLI logged in. [marvel in two minutes](/e1-tour/) on this site walks a recorded run of the core loop.

## Stage 1: one real harness

You need a harness on your PATH and logged in, for example Claude Code. The guide gives a one-seat manifest, and then:

```sh
marvel doctor first-seat.toml
marvel work first-seat.toml
```

The guide says this stage has not been run end to end: the `marvel doctor` step and the `marvel inject` reply were not run against a real harness. It also says Claude Code may stop at a menu on first start, that marvel never answers such a menu for you, and that on macOS the daemon should start from your own login terminal, so seats can reach the keychain. The proof is a reply to `marvel inject`, read with `marvel capture`. [Read and type into an agent's pane](/m3-tour/) runs both commands on the simulator, with a recording.

## Stage 2: the managed bus

You need nats-server 2.14.0 or newer. The bus is a cluster setting in `config.yaml` in your marvel home, with a managed `nats-server` service and an explicit listen address. After a daemon restart the proof is that `marvel bus status` prints `ready:    yes`. See [marvel bus status](/reference/marvel_bus_status/).

`marvel doctor` checks only that nats-server is on the PATH at that version. It does not check that the broker is running.

## Stage 3: seats that reach each other

The guide says this stage arrives with the director-mcp release, and describes nothing further. This page does the same.
