---
title: "What is blocked on me"
description: "One read-only command lists the unread mail waiting for each seat, and a second rolls it up by role, from a recorded run on a scratch bus."
---

Blockers get lost in scrollback when several sessions each wait on something. This page reads one recorded run in which two seats hold unread requests, and shows the two commands that list them without touching the mail.

Source: ArcavenAE/director, `cmd/director-mcp/unread.go`, at commit `79f537e201afb0413730992c3b883365161db1e3`, the commit the pinned `director-mcp` release was built from. Transcript: `transcripts/blocked-on-me.txt` in this repository, captured in CI by workflow run 50561349861 on a scratch bus, on 2026-12-20.

## The transcript

The text below is the committed transcript after its three header lines. Nothing in it ran on a live bus. Paths under `<scratch>` stand for the capture's scratch directory.

```plaintext
# a reviewer and a builder start and stay up, reading nothing
# alice sends the reviewer one request and the builder two
$ mcp alice send_message '{"to":"agent://demo/demo-reviewer-g1-0","workspace":"demo","cold":true,"performative":"REQUEST","text":"Review the staging change before the freeze."}'
{
  "message_id": "01MA8ER6024WWZ8H5W2ZZ4DT4S",
  "note": "accepted is not delivered or read; the recipient reports those (R-08)",
  "sequence": 1,
  "status": "accepted for delivery",
  "stream": "AGENT_INBOX",
  "tier": "local"
}
shim exit: 0

$ mcp alice send_message '{"to":"agent://demo/demo-builder-g1-0","workspace":"demo","cold":true,"performative":"REQUEST","text":"Rebuild the staging image."}'
{
  "message_id": "01MA8ER7691H87S8C5RM025HFJ",
  "note": "accepted is not delivered or read; the recipient reports those (R-08)",
  "sequence": 2,
  "status": "accepted for delivery",
  "stream": "AGENT_INBOX",
  "tier": "local"
}
shim exit: 0

$ mcp alice send_message '{"to":"agent://demo/demo-builder-g1-0","workspace":"demo","cold":true,"performative":"REQUEST","text":"Then tag it for the freeze."}'
{
  "message_id": "01MA8ER8CF79R741WFPP1TJBN6",
  "note": "accepted is not delivered or read; the recipient reports those (R-08)",
  "sequence": 3,
  "status": "accepted for delivery",
  "stream": "AGENT_INBOX",
  "tier": "local"
}
shim exit: 0

# what is waiting, per seat
$ director-mcp unread
AGENT_INBOX unread, read 2026-12-20T00:48:44Z
mcp_demo-reviewer-g1-0_01MA8ER36T88C6T2315M4RNPEJ  behind  pending 1 ack_pending 0 floor 0  oldest 3s (seq 1, 2026-12-20T00:48:41Z)  catching-up at 2026-12-20T00:48:38Z rev 79f537e201afb0413730992c3b883365161db1e3
mcp_demo-builder-g1-0_01MA8ER36XZ3YPSKJ69DK9S123  behind  pending 2 ack_pending 0 floor 0  oldest 2s (seq 2, 2026-12-20T00:48:42Z)  catching-up at 2026-12-20T00:48:38Z rev 79f537e201afb0413730992c3b883365161db1e3
alice  no live session
  dead durables: 5, pending 0 in total (--all to list)
exit: 0

# the same, one line per role
$ director-mcp unread --by-role
AGENT_INBOX unread, read 2026-12-20T00:48:44Z
demo/builder  holders 1  pending 2  oldest 2s  (behind 1)
demo/reviewer  holders 1  pending 1  oldest 3s  (behind 1)
exit: 0
```

## What it shows

Two seats stay up and read nothing. Alice sends the reviewer one request and the builder two. `director-mcp unread` then prints one line per seat: the reviewer is `behind` with `pending 1`, the builder is `behind` with `pending 2`, each with the age of its oldest unread message and the sequence number of that message. A line for `alice` reads `no live session`, and the last line counts the `dead durables`, the inbox records of shims that have stopped.

`director-mcp unread --by-role` prints one line per team and role: `demo/builder  holders 1  pending 2` and `demo/reviewer  holders 1  pending 1`. The role comes from the seat's inbox filter when a filter names a role. A seat with no role filter takes its role from its id, with the replica suffix and a leading team prefix removed. The transcript does not print the filters, but the role names it printed match the id rule: `demo-builder-g1-0` in team `demo` reads as role `builder`. The roll-up counts live seats only (`rollupRoles` in `unread.go`), which is why this run keeps its two seats up. The [shim reference](/director-shim/) on this site describes both commands as reads that acknowledge nothing.

## What it does not show

The seats here are held-open shims that never read, so every state is `behind`. A real fleet will show other states, and the run does not exercise them. The five dead durables come from the one-shot calls the capture script makes and say nothing about a fleet. The scratch bus has no hub, so no global mail is listed.
