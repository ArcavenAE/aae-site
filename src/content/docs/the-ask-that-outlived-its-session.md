---
title: "The ask that outlived its session"
description: "A request stays on the ledger after the seat that asked and the seat asked have both stopped, and one command reports whether anyone has read it."
---

A seat that dies in the middle of a question leaves the asker with nothing to look at. This page reads a recorded run in which the asker's shim and the recipient's shim have both stopped, and the ask can still be read back by its message id.

Source: ArcavenAE/director, `cmd/director-mcp/askreader.go` and `cmd/director-mcp/asklookup.go`, at commit `79f537e201afb0413730992c3b883365161db1e3`, the commit the pinned `director-mcp` release was built from. Transcript: `transcripts/ask-outlived.txt` in this repository, captured in CI by workflow run 50561414078 on a scratch bus, on 2026-12-20.

## The transcript

The text below is the committed transcript after its three header lines. Nothing in it ran on a live bus. Paths under `<scratch>` stand for the capture's scratch directory.

```plaintext
# bob starts and stops: the seat that will own the question is gone before it is asked
$ mcp bob set_presence '{"state":"idle"}'
{
  "note": "presence stays catching-up until every source is drained and wait_for_message has been called once since connect; your request is recorded and applies then",
  "requested": "idle",
  "state": "catching-up",
  "status": "presence recorded",
  "waiting": 0
}
shim exit: 0

# alice asks bob, and her own shim ends with the call
$ mcp alice send_message '{"to":"agent://demo/bob","workspace":"demo","cold":true,"performative":"REQUEST","text":"Deploy to staging now, or wait for the freeze to lift?"}'
{
  "message_id": "01MA8ESJ25SSH8DPFBH6XM00PC",
  "note": "accepted is not delivered or read; the recipient reports those (R-08)",
  "sequence": 1,
  "status": "accepted for delivery",
  "stream": "AGENT_INBOX",
  "tier": "local"
}
shim exit: 0

# no shim is running for either seat; the ledger reader makes one pass
$ director-mcp ask-reader --once
director-mcp ask-reader: not read: GLOBAL_PRESENCE: nats: no responders available for request
exit: 0

# the ask, by its message id
$ director-mcp asks --id 01MA8ESJ25SSH8DPFBH6XM00PC
01MA8ESJ25SSH8DPFBH6XM00PC: sent 0s ago, no acknowledgement yet
delivery: not_yet_read (the inbox's own read, not a reply)
partial: not every stream was read (GLOBAL_PRESENCE: nats: no responders available for request)
exit: 0
```

## What it shows

Bob starts and stops. Alice sends bob a request and her own shim ends with the call. With no shim running, `director-mcp ask-reader --once` makes one pass over the audit stream and `director-mcp asks --id <message id>` answers for that one message.

The answer reads `sent 0s ago, no acknowledgement yet` and `delivery: not_yet_read (the inbox's own read, not a reply)`. The delivery line is read from the inbox stream: it says no durable reader has acknowledged the message, and it says it is not a reply. The ask is still there to ask about, by the id the send returned.

## What it does not show

Both commands end with a gap: `not read: GLOBAL_PRESENCE: nats: no responders available for request`, and the `asks` answer says `partial: not every stream was read`. The scratch bus has no hub, so the global streams could not be read. The run shows no owner, no reply and no expiry, and it does not show the ask staying open for any length of time: it was read within a second of the send.
