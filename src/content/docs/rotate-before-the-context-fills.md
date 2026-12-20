---
title: "Rotate before the context fills"
description: "How a manifest asks a seat for its handoff when its context nears the limit, drawn from the manifest and the source, and why no run is shown."
---

A seat that works until its context is full gets compacted by the harness, and a handoff written after that is a worse one. This page describes the manifest setting that asks a seat for its handoff first and shifts it once the handoff is written. It was not captured: there is no transcript here, and the section below says why.

Source: ArcavenAE/marvel, `examples/auto-shift.toml`, `cmd/simulator/main.go`, `internal/api/store.go` and `internal/team/controller.go`, at commit `6480ccc0b61d2031475d5be1ae59a761ed692e72`. The manifest is [`examples/auto-shift.toml`](https://github.com/ArcavenAE/marvel/blob/6480ccc0b61d2031475d5be1ae59a761ed692e72/examples/auto-shift.toml) ([current version on main](https://github.com/ArcavenAE/marvel/blob/main/examples/auto-shift.toml)). Everything below is read from that commit; none of it was run for this page.

## The setting

The example manifest gives its one role a shift block:

```toml
    [team.role.shift]
    on = "context-pressure"
    headroom_tokens = 120000
    handoff = "~/handoffs/{session}.md"
    handoff_marker = "END HANDOFF"
```

The role also sets `context_window = 1000000`, so the limit is explicit. The manifest's own comments describe the rule. The trigger is a token remainder, not a percentage: when a live session's `context_tokens` rise above `context_limit - headroom_tokens`, marvel tells the seat to write its handoff to the declared file. With a window of 1,000,000 and a headroom of 120,000, that is above 880,000 tokens. Marvel starts the shift when the file ends in the `handoff_marker`. If the marker has not appeared by the end of the window, marvel reports `shift-handoff-missing` and leaves the seat running. A context-pressure condition without the `handoff` and `handoff_marker` pair is refused when the manifest is applied.

The events the manifest comments name are `team.shift-handoff-requested`, `team.shift-autotriggered` and `team.shift-started`.

## Why this page has no capture

The other pages in this group show a recorded run on a scratch daemon, with the marvel simulator standing in for the agents. A run of this manifest cannot show the trigger fire that way.

The simulator sends a context percentage and no token count. Its heartbeat is built in `cmd/simulator/main.go` from the session key, a token and a percentage, and it names no model. In `internal/api/store.go` the daemon records `ContextTokens` and resolves the context limit only when a heartbeat carries a token count above zero. The trigger in `internal/team/controller.go` skips a seat with no resolved limit and compares `ContextTokens` with `ContextLimit` minus the headroom. A simulator seat never has either, so the comparison cannot be true, whatever percentage it reports.

The paths that do supply tokens are a headless harness stream, or the statusline feed of an interactive `claude` session. Both need a real harness and a login, and the capture runner has neither. So there is no transcript, and this page makes no claim that a shift fired.

## What to read next

The [honest limits page](/honest-limits-max-age-handoff/) covers where rotation on age is partial. The [handoff story](/handoff/) covers asking a seat for a handoff as its context runs low.
