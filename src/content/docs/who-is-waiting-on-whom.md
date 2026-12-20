---
title: "Who is waiting on whom: the ask ledger"
description: "The ask ledger lists open requests and says how many are unanswered, from a recorded run with one answered ask and one open ask."
---

A lead who has handed out several questions needs to see which are still open. This page reads a recorded run of the ask ledger after one request was answered and one was not.

Source: ArcavenAE/director, `cmd/director-mcp/askreader.go` and `cmd/director-mcp/askledger.go`, at commit `79f537e201afb0413730992c3b883365161db1e3`, the commit the pinned `director-mcp` release was built from. Transcript: `transcripts/ask-ledger.txt` in this repository, captured in CI by workflow run 50561476073 on a scratch bus, on 2026-12-20.

## The transcript

The text below is the committed transcript after its three header lines. Nothing in it ran on a live bus. Paths under `<scratch>` stand for the capture's scratch directory.

```plaintext
# alice asks bob and carol one question each
$ mcp alice send_message '{"to":"agent://demo/bob","workspace":"demo","cold":true,"performative":"REQUEST","text":"Deploy to staging now, or wait for the freeze to lift?"}'
{
  "cold": "no consumer filters this subject yet: the message is stored and stays unread until a seat's durable filters it",
  "message_id": "01MA8ETRV5HNTH2WP5A2TA75MT",
  "note": "accepted is not delivered or read; the recipient reports those (R-08)",
  "sequence": 1,
  "status": "accepted for delivery",
  "stream": "AGENT_INBOX",
  "tier": "local"
}
shim exit: 0

$ mcp alice send_message '{"to":"agent://demo/carol","workspace":"demo","cold":true,"performative":"REQUEST","text":"Which image should the freeze tag?"}'
{
  "cold": "no consumer filters this subject yet: the message is stored and stays unread until a seat's durable filters it",
  "message_id": "01MA8ETT1T8N4FNREGXQAGZMHG",
  "note": "accepted is not delivered or read; the recipient reports those (R-08)",
  "sequence": 2,
  "status": "accepted for delivery",
  "stream": "AGENT_INBOX",
  "tier": "local"
}
shim exit: 0

# bob reads his question and answers it
$ mcp bob wait_for_message '{"max":1}'
{
  "message": {
    "schema_version": 1,
    "message_id": "01MA8ETRV5HNTH2WP5A2TA75MT",
    "conversation_id": "cid-01MA8ETRV5HNTH2WP5A2TA75MT",
    "sender": {
      "agent_id": "alice",
      "workspace": "demo",
      "instance": "01MA8ETREJWGE5NPHQ9NZ04ZY2",
      "principal": null
    },
    "recipient": {
      "address": "agent://demo/bob"
    },
    "performative": "REQUEST",
    "content": {
      "type": "text",
      "data": "Deploy to staging now, or wait for the freeze to lift?"
    },
    "sent_at": "2026-12-20T00:50:06Z",
    "trace": {
      "otel_traceparent": null
    }
  },
  "polled": [
    "local"
  ],
  "resumed": [
    "local inbox has no earlier durable for this seat, so it reads everything the stream still holds; 1 message(s) waiting"
  ],
  "tier": "local"
}
shim exit: 0

$ mcp bob send_message '{"to":"agent://demo/alice","workspace":"demo","cold":true,"performative":"INFORM","in_reply_to":"01MA8ETRV5HNTH2WP5A2TA75MT","text":"Wait. The freeze lifts at 14:00."}'
{
  "message_id": "01MA8ETWEW2KP7XG0SESVXJB76",
  "note": "accepted is not delivered or read; the recipient reports those (R-08)",
  "sequence": 3,
  "status": "accepted for delivery",
  "stream": "AGENT_INBOX",
  "tier": "local"
}
shim exit: 0

# carol has not answered; the ledger reader makes one pass
$ director-mcp ask-reader --once
director-mcp ask-reader: not read: GLOBAL_PRESENCE: nats: no responders available for request
exit: 0

# the ledger
$ director-mcp asks
asks at 2026-12-20T00:50:10Z: 2 rows (PARTIAL: not every stream was read; see gaps)
1. alarms
   none
2. blocked on whom
   none
3. rollup per owner role
   unresolved: open 1, unacked 1, blocked 0, oldest open 3s
   rollup per asker role
   demo/unresolved: no role declared: open 1, unacked 1, blocked 0, oldest open 3s
4. gaps
   not read: GLOBAL_PRESENCE: nats: no responders available for request
   open asks with no reply_by: 01MA8ETT1T8N4FNREGXQAGZMHG
   01MA8ETT1T8N4FNREGXQAGZMHG: owner agent://demo/carol unresolved (no record of this id)
   01MA8ETT1T8N4FNREGXQAGZMHG: asker alice unresolved (no role declared)
   a seat declared no role: the fix is marvel passing the role to the shim (SB-4)
exit: 0
```

## What it shows

Alice asks bob and carol one question each. Bob reads his and answers it with a reply that names the ask. `director-mcp ask-reader --once` makes one pass, and `director-mcp asks` prints the ledger: `2 rows`, with `open 1, unacked 1` and `oldest open 3s`. The one open ask is carol's, and the gaps section names it: `open asks with no reply_by`.

The ledger prints four numbered sections, and the first two are `alarms` and `blocked on whom`.

## What it does not show

Both of those sections read `none` in this run, so it shows no alarm and no blocked-on chain, and the page claims neither. The owner and the asker print as `unresolved`, with the shim's own explanation: `a seat declared no role: the fix is marvel passing the role to the shim (SB-4)`. The scratch bus has no hub, so the report is marked `PARTIAL`. The run shows the ledger counting open and answered asks; it does not show rollups by named role.
