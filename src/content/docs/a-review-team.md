---
title: "A review team in one manifest"
description: "One manifest declares three reviewers, an architect and a supervisor, and marvel starts all five, from a recorded run on a scratch daemon with the simulator."
---

A single agent has no second reader, so its blind spots go unchecked. This page reads one recorded run in which one manifest declared a review team in three roles (three reviewers, an architect and a supervisor), and marvel started the five sessions they make.

Source: ArcavenAE/marvel, `examples/review-team.toml`, at commit `6480ccc0b61d2031475d5be1ae59a761ed692e72`, the commit the pinned marvel release was built from. Transcript: `transcripts/review-team.txt` in this repository, captured in CI by workflow run 50570971312 on a scratch marvel daemon, on 2026-12-20. The manifest is [`examples/review-team.toml`](https://github.com/ArcavenAE/marvel/blob/6480ccc0b61d2031475d5be1ae59a761ed692e72/examples/review-team.toml) at that commit, unchanged.

## The transcript

The text below is the committed transcript after its three header lines. It ran on a scratch daemon under a scratch home, with no login and no model call. Each role runs the marvel simulator, which stands in for an agent.

```plaintext
# apply the review team: three reviewers, an architect and a supervisor
$ marvel work examples/review-team.toml
workspace/review ready
exit: 0

# the sessions
$ marvel get sessions --columns team,role,name,state,health
TEAM         ROLE        AGENT NAME                   STATE    HEALTH
code-review  architect   code-review-architect-g1-0   running  healthy
code-review  reviewer    code-review-reviewer-g1-0    running  healthy
code-review  reviewer    code-review-reviewer-g1-1    running  healthy
code-review  reviewer    code-review-reviewer-g1-2    running  healthy
code-review  supervisor  code-review-supervisor-g1-0  running  healthy
exit: 0
```

## What it shows

The manifest declares one team, `code-review`, in a workspace named `review`. It has three roles: `reviewer` with three replicas, `architect` with one, and `supervisor` with one. Each role has its own runtime arguments and its own health check, and the architect has a restart policy of `on-failure`. `marvel work` applied the manifest and printed `workspace/review ready`.

`marvel get sessions` then listed five sessions: three reviewers, the architect and the supervisor. All five read `running` and `healthy` when the command ran, a few seconds after the apply.

`marvel get sessions` on a team of one supervisor and three workers is recorded in [marvel in two minutes](/e1-tour/), where the apply runs off screen.

## What it does not show

The simulator prints status lines and sends heartbeats. It does not review anything, so the run shows the shape of a review team and that marvel starts it, and nothing about the quality of reviews. The supervisor role names a script in the manifest; the run does not show what that script did. The manifest also declares an endpoint, which the run does not exercise. The sessions were read once, so the run says nothing about how long they stay healthy.
