---
title: See what your agents spend, and cap it
description: How much of each account's limit your agents have used, what they cost, a warning near the limit, and a cap on how many can run.
---

Marvel shows how much of each account's limit your agents have used, and refuses to start more agents than a cap you set.

<div class="aae-row aae-row-even">
<div>

## The need

You do not know how close your agents are to a plan limit, or what they cost, until they stop.

## What works today

- One list with each agent's account limits, estimated cost and context. An agent's context is the text it can work with at once.
- A history of the account readings.
- A recorded warning when an account nears its limit. It only reports.
- A cap on how many agents a team runs, and on the tokens it uses. Tokens are the pieces of text a model reads and writes.
- A fresh agent in place of one whose context is nearly full, once you set that up.

</div>
<div>

## Not built

- There is no cap in dollars. Marvel does not enforce `max_cost_usd`, `max_team_rss_bytes` or `max_session_ctx_percent`, so it refuses a team file (the file that lists your agents) that sets one of them.
- Nothing pauses an agent because its account is nearly used up.
- Automatic account moves are not ready for use. Marvel has an early feature, off by default, that can start replacement Claude Code agents on another login after the old agents write their notes. Its [change notes](https://github.com/ArcavenAE/marvel/pull/1945) say that known gaps must be closed before it is enabled and list a move with live agents as not run. You decide which account does which work.

</div>
</div>

<div class="aae-row aae-row-even">
<div>

## The view

```sh wrap
marvel get sessions --columns team,role,account,5h,7d,7d-reset,cost,context,llm
```

Add `-w` to keep it live. See [marvel get](/reference/marvel_get/).

| Column | What it shows |
|---|---|
| `team` | the agent's team |
| `role` | the agent's job in the team |
| `account` | the account the reading belongs to: the name you gave it in the `display.account_names` map in `~/.marvel/config.yaml`, else the label in the team file, else a short key |
| `5h` | percent used of the five-hour limit, headed 5H% |
| `7d` | percent used of the seven-day limit, headed 7D% |
| `7d-reset` | time until the seven-day limit starts again, as `+2d3h` or `+47m`; `now` once it has passed |
| `cost` | Claude Code's own running cost total, marked `~`: an estimate at list price and not a bill. Under a subscription it measures usage, not money |
| `context` | how full the agent's context is, headed CTX% |
| `llm` | the model the agent is using |

</div>
<div>

## How to read it

A `-` means there is no reading, which is not the same as zero. A `?` after a limit's percentage means the reading is old and the number is the last one seen. A `?` in CTX% means the size of the model's context is unknown or in doubt. Add the `read` column to see how old each account reading is.

The limits and the cost come from the tool the agent runs in:

- **Claude Code** reports them for an agent you can type to, once the agent's `runtime` block in the team file has the line `context_feed = "statusline"` and Claude Code includes them in its status data. Only these agents fill the COST column.
- **Codex** reports its limits when the agent is started from a team file. Marvel sets that up itself, so you add no line. Codex reports no cost.

Agents that share an account repeat the same limit figures, so do not add them up.

## Reading history

```sh wrap
marvel get account-readings
marvel get account-readings --since 1h -o json
```

Each reading has the account, the limit, the percent used, the reset time, when it was seen and the agent that reported it. The list goes back eight days, also after a restart. The files behind it stay on your machine for 90 days, unless you change that. `--account` keeps the accounts whose key contains the text you give. Your provider's own usage page stays the authority.

</div>
</div>

<div class="aae-row aae-row-even">
<div>

## A warning near the limit

Marvel records a warning when an account reaches 80% of a limit, once for each five-hour or seven-day period. To change the level, set `account_warn_percent` in `~/.marvel/config.yaml` on the machine Marvel runs on; 0 turns it off. After a restart Marvel can report the same period again. The warning is a report: nothing pauses or is refused because of it.

```sh wrap
marvel events --kind account.window-near-limit
```

</div>
<div>

## Acting before the context limit

Marvel can replace an agent that is running low on context. It asks when fewer than `headroom_tokens` are left. The agent writes its notes to a file, and Marvel waits for the line that marks them as finished and then starts a fresh agent. An agent that has not written its notes keeps running. This goes in the team file, under the agent's role:

```toml
[team.role.shift]
handoff = "~/.marvel-handoffs/{session}.md"
handoff_marker = "END HANDOFF"
handoff_window = "5m"
any = [
  { on = "context-pressure", headroom_tokens = 120000 },
]
```

This needs a context reading for the agent, so a Claude Code agent you can type to needs the `context_feed` line here too. It watches the context, not the account's limits. [Hand off to a fresh agent](/handoff/) has the details, and [marvel shift](/reference/marvel_shift/) does the same by hand.

</div>
</div>

<div class="aae-row aae-row-even">
<div>

## A ceiling on what a team starts

A team with a `budget` block in its file is refused an agent that would cross the cap. A team without one has no cap. This is Marvel's [budget example](https://github.com/ArcavenAE/marvel/blob/main/examples/demo-act4-budget.toml) without its comments. It runs `sleep` in place of an agent, so it needs no sign-in. `replicas` is how many copies of the agent run:

```toml
[workspace]
name = "fanout"

[[team]]
name = "crew"

  [team.budget]
  max_sessions = 6

  [[team.role]]
  name = "crew"
  replicas = 3

    [team.role.runtime]
    image = "generic"
    command = "sleep"
    args = ["3600"]
```

Two caps are enforced:

- `max_sessions` counts every agent of the team that is running, starting or waiting to restart, including ones started with `marvel run`. A file that asks for more agents than its own cap is refused when it is read. Replacing a role's agents with `marvel shift` is exempt, so a role can run up to twice its number while the new agents start.
- `max_tokens` counts the tokens read, written and used for reasoning, and only in runs Marvel can measure: Claude Code, Codex and opencode when they take one prompt and exit. An agent you can type to does not count toward it. A team that sets `max_tokens` and has no agent Marvel can measure is refused when you start it. Reaching the cap refuses new agents; agents already running go on and can pass it. A used-up token cap also refuses `marvel shift`. The count starts over when Marvel restarts. `on_unmeasured` says what happens while there is no count yet: `admit` (the default, and recorded) or `refuse`.

Starting fewer agents is never refused, and neither is replacing one that crashed.

</div>
<div>

### What the refusal says

From a copy of Marvel's source, start the example, then ask for more than the cap allows:

```sh wrap
marvel work examples/demo-act4-budget.toml
marvel scale fanout/crew --role crew --replicas 40
marvel get budgets
marvel events --kind admission.refused
```

The second line asks for 40 agents under a cap of 6, so Marvel refuses it, shows the sum and leaves the team as it was. This is the error, as Marvel's demo guide records it, wrapped as it is there:

```text
Error: fanout/crew: refused 37 of 37 spawn(s) for role crew: 3 live +
37 requested sessions exceeds max_sessions=6 (trigger=scale). Nothing
changed; raise the budget in the manifest or free headroom first
```

"Spawn" means start, and the "manifest" is the team file. Marvel also prints the command's general help under the error; the message is the part above it. The command exits with status 1.

"Nothing changed" can be checked: `marvel get teams` and `marvel get sessions` still show three agents. Marvel refuses all 37 together and starts none of them.

The refusal is recorded once, as an `admission.refused` event whose `trigger=scale` names the command that asked. Before the request, `marvel get budgets` shows a limit of 6, 3 running and room for 3 more.

Source: ArcavenAE/marvel, `docs/demo.md` (Act 4, beats 4a to 4c), at commit `6480ccc0b61d2031475d5be1ae59a761ed692e72`. The guide records this act as verified end to end on 2026-09-04. The note on account moves was read at commit `fe23a668`.

</div>
</div>
