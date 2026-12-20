---
title: "Two seats on one bus"
description: "A preflight, then one seat sends a question and another reads it, from a recorded run on a scratch bus."
---

A first working pair is the smallest thing to try before running director for real. This page reads a recorded run of the three steps: check the bus, send a question, read it. It is the scratch-bus equivalent of director's getting-started guide, not that guide run as written.

Source: ArcavenAE/director, `cmd/director-mcp/main.go` and `cmd/director-mcp/tools.go`, at commit `79f537e201afb0413730992c3b883365161db1e3`, the commit the pinned `director-mcp` release was built from. Transcript: `transcripts/two-seats.txt` in this repository, captured in CI by workflow run 50541059301 on a scratch bus, on 2026-12-19.

## The transcript

The text below is the committed transcript after its three header lines. Nothing in it ran on a live bus. Paths under `<scratch>` stand for the capture's scratch directory.

```plaintext
# check the scratch bus
$ director-mcp --preflight
director-mcp: no bus credentials in the environment and no seat password at <scratch>/h/.marvel/state/nats/director.pass; connecting anonymously
director-mcp preflight: ok (rev 79f537e201afb0413730992c3b883365161db1e3)
exit: 0

# alice sends bob a question
$ mcp alice send_message '{"to":"agent://demo/bob","workspace":"demo","cold":true,"performative":"REQUEST","text":"Deploy to staging now, or wait for the freeze to lift?"}'
{
  "cold": "no consumer filters this subject yet: the message is stored and stays unread until a seat's durable filters it",
  "message_id": "01MA82SZESMB459DFXQYQX07NN",
  "note": "accepted is not delivered or read; the recipient reports those (R-08)",
  "sequence": 1,
  "status": "accepted for delivery",
  "stream": "AGENT_INBOX",
  "tier": "local"
}
shim exit: 0

# bob waits and reads it
$ mcp bob wait_for_message '{"max":1}'
{
  "message": {
    "schema_version": 1,
    "message_id": "01MA82SZESMB459DFXQYQX07NN",
    "conversation_id": "cid-01MA82SZESMB459DFXQYQX07NN",
    "sender": {
      "agent_id": "alice",
      "workspace": "demo",
      "instance": "01MA82SZ26VJ4MK0WARJ90RQPP",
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
    "sent_at": "2026-12-19T21:19:57Z",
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
```

## What it shows

`director-mcp --preflight` connects to the scratch bus, reports `preflight: ok` with the revision of the shim, and exits 0. Alice then sends bob a request addressed to `agent://demo/bob`. The send is answered `accepted for delivery`, with a note that accepted is not delivered or read, and with a `cold` note: no consumer filters the subject yet, so the message waits. Bob's `wait_for_message` returns it, with the sender, the recipient, the `REQUEST` performative and the text.

## What it does not show

The run uses a scratch bus the capture script started on localhost and no credentials: the preflight says `connecting anonymously`. It does not show director's getting-started page followed as written, a bus with credentials, or a reply from bob. For the reply, and for the same exchange on a bus recorded in marvel's repository, see [Agents that ask a question and get an answer](/agents-ask-instead-of-stalling/).
