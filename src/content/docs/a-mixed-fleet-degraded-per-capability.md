---
title: "A mixed fleet, degraded per capability"
description: "The roster flags a live seat whose inbox record is gone, so mail sent to it has no reader, from a recorded run before and after the record is removed."
---

A fleet owner needs to know which seats can still receive mail, because a send to a seat that cannot is accepted all the same. This page reads a recorded run in which one live seat loses its inbox record and the roster says so.

Source: ArcavenAE/director, `cmd/director-mcp/roster_durable.go`, at commit `79f537e201afb0413730992c3b883365161db1e3`, the commit the pinned `director-mcp` release was built from. Transcript: `transcripts/mixed-fleet.txt` in this repository, captured in CI by workflow run 50561828266 on a scratch bus, on 2026-12-20.

## The transcript

The text below is the committed transcript after its three header lines. Nothing in it ran on a live bus. Paths under `<scratch>` stand for the capture's scratch directory.

```plaintext
# three seats start and stay up
# the roster with every seat able to receive
$ mcp alice list_roster '{}'
{
  "count": 4,
  "present": [
    {
      "ack_pending": 0,
      "agent_id": "alice",
      "connected_at": "2026-12-20T00:53:53Z",
      "durable": "present",
      "instance": "01MA8F1PK2NYVXEDCD5QDN8FA5",
      "oldest_pending_s": 0,
      "pid": 3508,
      "pidspace": "<pidspace>",
      "rev": "79f537e201afb0413730992c3b883365161db1e3",
      "state": "catching-up",
      "team": "demo",
      "tier": "local",
      "ts": "2026-12-20T00:53:53Z",
      "unread": 0,
      "unread_raw": 0,
      "unread_source": "broker-raw",
      "waiting": 0,
      "workspace": "demo"
    },
    {
      "ack_pending": 0,
      "agent_id": "demo-courier-g1-0",
      "connected_at": "2026-12-20T00:53:49Z",
      "durable": "present",
      "instance": "01MA8F1JZ853WFMFSQT5WPVT4V",
      "oldest_pending_s": 0,
      "pid": 3388,
      "pidspace": "<pidspace>",
      "rev": "79f537e201afb0413730992c3b883365161db1e3",
      "state": "catching-up",
      "team": "demo",
      "tier": "local",
      "ts": "2026-12-20T00:53:49Z",
      "unread": 0,
      "unread_raw": 0,
      "unread_source": "broker-raw",
      "waiting": 0,
      "workspace": "demo"
    },
    {
      "ack_pending": 0,
      "agent_id": "demo-scribe-g1-0",
      "connected_at": "2026-12-20T00:53:49Z",
      "durable": "present",
      "instance": "01MA8F1JZ0YK2PXQTS7JP9X3DD",
      "oldest_pending_s": 0,
      "pid": 3379,
      "pidspace": "<pidspace>",
      "rev": "79f537e201afb0413730992c3b883365161db1e3",
      "state": "catching-up",
      "team": "demo",
      "tier": "local",
      "ts": "2026-12-20T00:53:49Z",
      "unread": 0,
      "unread_raw": 0,
      "unread_source": "broker-raw",
      "waiting": 0,
      "workspace": "demo"
    },
    {
      "ack_pending": 0,
      "agent_id": "demo-writer-g1-0",
      "connected_at": "2026-12-20T00:53:49Z",
      "durable": "present",
      "instance": "01MA8F1JYWGBMTH1BHBJ5CJKK2",
      "oldest_pending_s": 0,
      "pid": 3377,
      "pidspace": "<pidspace>",
      "rev": "79f537e201afb0413730992c3b883365161db1e3",
      "state": "catching-up",
      "team": "demo",
      "tier": "local",
      "ts": "2026-12-20T00:53:49Z",
      "unread": 0,
      "unread_raw": 0,
      "unread_source": "broker-raw",
      "waiting": 0,
      "workspace": "demo"
    }
  ]
}
shim exit: 0

# the courier's inbox durable is removed from the bus
$ nats --server nats://127.0.0.1:53347 consumer rm AGENT_INBOX mcp_demo-courier-g1-0_01MA8F1JZ853WFMFSQT5WPVT4V --force

# the roster again
$ mcp alice list_roster '{}'
{
  "count": 4,
  "present": [
    {
      "ack_pending": 0,
      "agent_id": "alice",
      "connected_at": "2026-12-20T00:53:54Z",
      "durable": "present",
      "instance": "01MA8F1QV47WQXKM862NT5G4VA",
      "oldest_pending_s": 0,
      "pid": 3558,
      "pidspace": "<pidspace>",
      "rev": "79f537e201afb0413730992c3b883365161db1e3",
      "state": "catching-up",
      "team": "demo",
      "tier": "local",
      "ts": "2026-12-20T00:53:54Z",
      "unread": 0,
      "unread_raw": 0,
      "unread_source": "broker-raw",
      "waiting": 0,
      "workspace": "demo"
    },
    {
      "agent_id": "demo-courier-g1-0",
      "connected_at": "2026-12-20T00:53:49Z",
      "durable": "missing",
      "durable_note": "AGENT_INBOX has no durable mcp_demo-courier-g1-0_01MA8F1JZ853WFMFSQT5WPVT4V for this live session",
      "flags": [
        "no-durable"
      ],
      "instance": "01MA8F1JZ853WFMFSQT5WPVT4V",
      "oldest_pending_s": 0,
      "pid": 3388,
      "pidspace": "<pidspace>",
      "rev": "79f537e201afb0413730992c3b883365161db1e3",
      "state": "catching-up",
      "team": "demo",
      "tier": "local",
      "ts": "2026-12-20T00:53:49Z",
      "waiting": 0,
      "workspace": "demo"
    },
    {
      "ack_pending": 0,
      "agent_id": "demo-scribe-g1-0",
      "connected_at": "2026-12-20T00:53:49Z",
      "durable": "present",
      "instance": "01MA8F1JZ0YK2PXQTS7JP9X3DD",
      "oldest_pending_s": 0,
      "pid": 3379,
      "pidspace": "<pidspace>",
      "rev": "79f537e201afb0413730992c3b883365161db1e3",
      "state": "catching-up",
      "team": "demo",
      "tier": "local",
      "ts": "2026-12-20T00:53:49Z",
      "unread": 0,
      "unread_raw": 0,
      "unread_source": "broker-raw",
      "waiting": 0,
      "workspace": "demo"
    },
    {
      "ack_pending": 0,
      "agent_id": "demo-writer-g1-0",
      "connected_at": "2026-12-20T00:53:49Z",
      "durable": "present",
      "instance": "01MA8F1JYWGBMTH1BHBJ5CJKK2",
      "oldest_pending_s": 0,
      "pid": 3377,
      "pidspace": "<pidspace>",
      "rev": "79f537e201afb0413730992c3b883365161db1e3",
      "state": "catching-up",
      "team": "demo",
      "tier": "local",
      "ts": "2026-12-20T00:53:49Z",
      "unread": 0,
      "unread_raw": 0,
      "unread_source": "broker-raw",
      "waiting": 0,
      "workspace": "demo"
    }
  ]
}
shim exit: 0
```

## What it shows

Three seats stay up, and `list_roster` returns four rows, the three seats and the caller. Every row reads `"durable": "present"`. The capture then removes the courier's inbox record from the scratch bus with the `nats` command shown in the transcript, and calls `list_roster` again. The courier's row now reads `"durable": "missing"`, with a note that `AGENT_INBOX has no durable` for this live session, and the flag `no-durable`. Its unread counts are gone from the row. The scribe's and the writer's rows are unchanged. The caller's row differs only in `connected_at`, `instance`, `pid` and `ts`, because each `list_roster` call in the capture starts a new shim.

The roster still lists the courier as live. The flag is what separates a seat that is up from a seat that can receive. [Real failures of director, as its own findings record them](/real-failures-and-fixes/) describes the same family of failure seen on a production bus.

## What it does not show

The seats here are the same kind of shim, so the run shows one cause of a deaf seat, a removed durable, and no harness that lacks a receive path. The `pidspace` value in each row is replaced with `<pidspace>` by the capture script, because it names the machine the capture ran on. The capture runs on a bus with no hub, so only the local tier is shown.
