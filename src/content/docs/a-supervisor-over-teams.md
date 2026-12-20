---
title: "A supervisor over teams"
description: "A supervisor role names the teams it supervises, and marvel puts the matching role inboxes in the broker's config, from a recorded run on a scratch daemon."
---

A supervisor is only useful if it can reach the teams it watches, and they can reach it, without every seat being able to message every other. This page reads one recorded run in which a manifest names the teams a supervisor supervises, and shows the role inboxes marvel wrote into the broker's config for it.

Source: ArcavenAE/marvel, `examples/supervises.toml`, `internal/bus/supervises.go` (`SupervisedGrants`) and `internal/bus/manager.go`, at commit `6480ccc0b61d2031475d5be1ae59a761ed692e72`, the commit the pinned marvel release was built from. Transcript: `transcripts/supervises.txt` in this repository, captured in CI by workflow run 50571294092 on a scratch marvel daemon, on 2026-12-20. The original manifest is [`examples/supervises.toml`](https://github.com/ArcavenAE/marvel/blob/6480ccc0b61d2031475d5be1ae59a761ed692e72/examples/supervises.toml) ([current version on main](https://github.com/ArcavenAE/marvel/blob/main/examples/supervises.toml)) at that commit.

## The manifest, and the lines the run changed

`examples/supervises.toml` has three teams in one workspace, `ws1`. The `ops` team has a `supervisor` role that names `supervises = ["alpha", "beta"]`. The `alpha` team has an `architect` role and the `beta` team has a `lead` role. Each role runs `claude`.

The capture runner has no `claude`, so the run does not use the original. It uses a copy in which only the `image` and `command` line of each role differs. The first beat of the transcript is a `diff` of the two files: six lines change, two for each of the three roles.

| In the original | In the copy the run used |
|---|---|
| `image = "claude"` | `image = "simulator"` |
| `command = "claude"` | `command = "../bin/simulator"` |

The `supervises` line, the role names and every other line are the same in both files. The simulator is a stand-in that prints status lines and sends heartbeats. The run therefore says nothing about how `claude` behaves under this manifest.

## The transcript

The text below is the committed transcript after its three header lines. It ran on a scratch daemon under a scratch home, with a managed message bus on localhost, no login and no model call. `<broker-config>` stands for the directory where the scratch daemon wrote the broker's configuration files.

```plaintext
# the manifest runs claude, which this machine does not have, so the run uses a copy: only each role's image and command lines differ
$ diff orig/supervises.toml examples/supervises.toml
33,34c33,34
<     image = "claude"
<     command = "claude"
---
>     image = "simulator"
>     command = "../bin/simulator"
44,45c44,45
<     image = "claude"
<     command = "claude"
---
>     image = "simulator"
>     command = "../bin/simulator"
55,56c55,56
<     image = "claude"
<     command = "claude"
---
>     image = "simulator"
>     command = "../bin/simulator"

# apply the three teams
$ marvel work examples/supervises.toml
workspace/ws1 ready
exit: 0

# the sessions of the three teams
$ marvel get sessions --columns team,role,name,state
TEAM   ROLE        AGENT NAME            STATE
alpha  architect   alpha-architect-g1-0  running
beta   lead        beta-lead-g1-0        running
ops    supervisor  ops-supervisor-g1-0   running
exit: 0

# the role inboxes marvel put in the broker's config for the supervisor and the two teams it names
$ grep -ho 'agent\.ws1\.[a-z]*\.role\.[a-z]*\.inbox' <broker-config>/*.conf | sort -u
agent.ws1.alpha.role.architect.inbox
agent.ws1.beta.role.lead.inbox
agent.ws1.ops.role.supervisor.inbox
```

## What it shows

`marvel work` applied the copy and printed `workspace/ws1 ready`. `marvel get sessions` then listed three sessions, one per team: `ops-supervisor-g1-0`, `alpha-architect-g1-0` and `beta-lead-g1-0`, all `running`.

The last beat is not a marvel command. It searches the broker's configuration files, which marvel wrote, for role inbox subjects, and prints each once. Three appear: `agent.ws1.ops.role.supervisor.inbox`, `agent.ws1.alpha.role.architect.inbox` and `agent.ws1.beta.role.lead.inbox`. They are role inboxes, named by workspace, team and role, and none of them names a seat or contains a wildcard. The command prints the subjects only, so it does not show which user may publish to which of them.

## What the source says the grant is

This part is read from `SupervisedGrants` and its comments at the same commit, and the run does not demonstrate it. A supervisor role gets the role inbox of every role of each team it names. Every role of a named team gets the supervisor role's inbox and nothing else. Only role inboxes are granted, so the grant does not change when a seat shifts. A named team that is not applied in the supervisor's workspace grants nothing until it is applied, and marvel reports the unresolved name as `bus.supervises-unresolved`.

## What it does not show

The run does not show a message sent, allowed or refused, so it does not show that the grant works as the source describes. It does not show a team the supervisor does not name being refused. It lists the subjects that exist in the config and nothing about who holds them.
