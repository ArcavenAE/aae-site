---
title: Permissions that follow the manifest
description: How marvel re-projects an edited permission contract into a running agent's settings, and why the new permissions take effect only on the next spawn.
---

An edited grant that nobody notices is a security problem, and so is one that looks applied and is not. marvel's demo runbook shows both halves: the edit reaches the agent's settings file at once, and the agent keeps its old permissions until it next starts. This page reads that act.

Source: ArcavenAE/marvel, `docs/demo.md` (Act 3), `examples/policy-projection.toml` and `examples/policy-projection-v2.toml`, at commit `6480ccc0b61d2031475d5be1ae59a761ed692e72`. The harness support statement comes from `docs/feature-matrix.md` in the same commit.

The runbook says every command in it was run top to bottom against a live daemon on 2026-07-31, except where a later beat carries its own verification date. The act itself carries no later date; its shift extension, below it in the runbook, does. The act needs the `claude` binary on the PATH, and the runbook says the projection events fire because marvel writes the file, whether or not claude is signed in.

## The contract

`policy-projection` declares a policy named `reviewer-contract`, version 1, and a claude reviewer that references it. The policy is read-only:

```toml
[[policy]]
name = "reviewer-contract"
version = "1"

  [policy.settings.permissions]
  allow = ["Read", "Grep", "Glob"]
  deny = ["Bash", "Write", "Edit"]
```

```sh
marvel work examples/policy-projection.toml
marvel get policies
marvel events --kind policy.projected
```

The first `policy.projected` event reads "projected at spawn".

## The edit

`policy-projection-v2` is the same workspace, team and role with the policy edited. Version 2 allows `Edit` and adds a `SessionStart` hook. Applying it over the running v1 state gives a second `policy.projected` event, "re-projected after manifest change", and `marvel get sessions` shows the same session at the same generation.

The runbook records that marvel rewrote the running session's settings file in place, and that a verified run showed the file change from the v1 allow and deny lists to the v2 lists plus the hook. It does not restart the agent.

## Why the agent keeps the old permissions

Claude Code re-reads the statusline and context-feed settings live, but it resolves permissions at session start. So the `Edit` that v2 now allows arrives when the session next spawns, and the event says so (marvel#313). To apply it now, shift the role, which starts a new generation with the v2 permissions:

```sh
marvel shift policy-demo/review-squad --role reviewer
```

The runbook states the consequence plainly: re-projection is not a way to revoke a capability from a running agent in the middle of an incident. The file changes. The agent does not.

## Which harnesses

The same runbook says roles whose harness has no Claude Code settings surface (codex, opencode, generic) log the policy as advisory and are not projected, and that nothing is dropped silently. The feature matrix lists policy projection as supported by claude and forestage only.
