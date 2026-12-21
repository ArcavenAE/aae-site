---
title: Recover a session that died while nobody watched
description: What marvel does when a session's pane vanishes, a role is removed from the manifest, or a role's health fails, from the recovery act of marvel's demo runbook.
---

A session that dies at night costs you the work it held, so it matters whether the team heals itself and how long that takes. marvel's demo runbook runs three kinds of loss against a live daemon and records the event each one produces. This page reads that runbook.

Source: ArcavenAE/marvel, `docs/demo.md` (Act 1) and `examples/demo-act1-recovery.toml`, `examples/demo-act1-roles.toml`, `examples/demo-act1-roles-removed.toml`, `examples/demo-act1-health.toml`, at commit `6480ccc0b61d2031475d5be1ae59a761ed692e72`.

The runbook says every command in it was run top to bottom against a live daemon on 2026-07-31, except where a later beat carries its own verification date. This page makes no claim that the acts run as written on a later build.

## A pane is lost

The recovery manifest runs two `sleep` workers with a process-alive healthcheck:

```toml
[workspace]
name = "recover"

[[team]]
name = "line"

  [[team.role]]
  name = "worker"
  replicas = 2

    [team.role.runtime]
    image = "generic"
    command = "sleep"
    args = ["3600"]

    [team.role.healthcheck]
    type = "process-alive"
    timeout = "10s"
    failure_threshold = 3
```

The runbook kills one worker's pane from outside marvel, the way a crashed agent process would vanish, then reads the events:

```sh
marvel work examples/demo-act1-recovery.toml
marvel events --kind session.crashed
marvel events --kind session.created
marvel get sessions
```

On an unplanned pane loss the pair of events is `session.crashed` followed by `session.created`. The runbook measured the crash landing within about 2 seconds of the kill and the replacement about 62 seconds after it, on 2026-08-09.

The wait is deliberate. marvel charges the role a restart for each vanished pane. The first charge sets a 60-second window, the second 2 minutes, the third 4 minutes, doubling to a 5-minute ceiling. That backoff stops a process that exits on startup from respawning in a tight loop.

Nothing announces the wait. In the meantime the crashed row in `marvel get sessions` is the whole signal: it keeps its place with a blank `DESK` and `RSS` at `0B` until the replacement spawns.

## You delete it yourself

If you remove the session with marvel's own command, marvel treats it as an operator-initiated delete and not a crash. The runbook says there is no backoff and the replacement spawns promptly:

```sh
marvel kill recover/line-worker-g1-1
marvel events --kind session.deleted
marvel events --kind session.created
```

### Watch a kill and a restart

The recording below kills a session with the same command and lists it again, running with a short age. It runs a `caffeinate` session on macOS, so it shows no `events` output. The [page for it](/c3-tour/) shows each step.

<video controls preload="none" width="100%" src="/media/marvel/alpha-20261130-043244-98aeef4/c3.mp4"></video>

## A role leaves the manifest

Applying a manifest that drops a role drains that role's sessions. With `demo-act1-roles-removed`, which is the roles team without its `helper`:

```sh
marvel work examples/demo-act1-roles-removed.toml
marvel events --kind role.removed
marvel events --kind session.deleted
```

The runbook shows the `role.removed` message as "role removed from manifest, drained 2 session(s)", with one `session.deleted` per drained helper.

## Health fails

The health manifest runs three `sleep` roles that never send a heartbeat, so each goes stale and marvel applies that role's restart policy:

| Role | Policy | What the runbook records |
|---|---|---|
| `restarter` | `restart_policy = always` | restarts on every staleness, with a growing backoff, so its row is more often missing from the table than present |
| `failstop` | `restart_policy = never` | the session is marked failed and the role goes terminal; the failed row and its pane stay for post-mortem |
| `capped` | `restart_policy = always`, `max_restarts = 1` | restarts once, then emits `role.saturated` and `session.failed` and is not respawned |

The runbook adds a caution that applies to any recovery check: read the table after the events, every time. An event alone cannot show a state defect.

## What it does not show

The runbook marks one health event, `health.crashloop-backoff`, as not observable through these beats, because the session is deleted the moment it restarts. It lists three more recovery cases that this page leaves out: a stuck shift, the loss of a whole role, and a second daemon finding state it does not own. They are in `docs/demo.md` under 1d to 1f.
