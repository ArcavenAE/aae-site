---
title: "A relay the shim refuses, and the record it leaves"
description: "A send that names an ask id with no record is refused before anything is published, and the refusal is written to the audit log and read back."
---

A send that claims to answer an operator ask should not go out if the ask is not on record. This page reads a recorded run in which the shim refuses such a send, prints where it recorded the refusal, and reads that record back.

Source: ArcavenAE/director, `cmd/director-mcp/sendask.go`, `cmd/director-mcp/bus.go` and `cmd/director-mcp/auditlookup.go`, at commit `79f537e201afb0413730992c3b883365161db1e3`, the commit the pinned `director-mcp` release was built from. Transcript: `transcripts/relay-refused.txt` in this repository, captured in CI by workflow run 50561609316 on a scratch bus, on 2026-12-20.

## The transcript

The text below is the committed transcript after its three header lines. Nothing in it ran on a live bus. Paths under `<scratch>` stand for the capture's scratch directory.

```plaintext
# the scratch asks.jsonl is absent
# alice sends bob a relay that names an ask the shim has no record of (I-0 is a placeholder in the shim's required format, not a real ask)
$ mcp alice send_message '{"to":"agent://demo/bob","workspace":"demo","cold":true,"performative":"REQUEST","text":"Relay the freeze notice to bob.","ask":"I-0"}'
send_message: ask "I-0" is not recorded in asks.jsonl; nothing sent; audit: recorded agent.audit seq 1 on cluster scratch
tool result: error
shim exit: 0

# the audit record of that refusal, by the sequence the refusal printed
$ mcp alice audit_lookup '{"cluster":"scratch","seq":1}'
{
  "cluster": "scratch",
  "envelope": {
    "schema_version": 1,
    "message_id": "01MA8EX5EM1KBYA8R82DVYZYNN",
    "conversation_id": "cid-01MA8EX5EM1KBYA8R82DVYZYNN",
    "sender": {
      "agent_id": "alice",
      "workspace": "demo",
      "instance": "01MA8EX521XDN6SGCTMAWH0T3W",
      "principal": null
    },
    "recipient": {
      "address": "agent://demo/bob"
    },
    "performative": "REQUEST",
    "content": {
      "type": "text",
      "data": "Relay the freeze notice to bob."
    },
    "sent_at": "2026-12-20T00:51:24Z",
    "trace": {
      "otel_traceparent": null
    }
  },
  "msg_id": "01MA8EX5EM1KBYA8R82DVYZYNN-refused",
  "outcome": "refused",
  "refusal": "send_message: ask \\"I-0\\" is not recorded in asks.jsonl; nothing sent",
  "seq": 1,
  "stage": "validate",
  "stream_created": "2026-12-20T00:51:24.326718032Z",
  "subject": "agent.audit",
  "time": "2026-12-20T00:51:24.757300334Z"
}
shim exit: 0
```

## What it shows

The harness first checks that the scratch `asks.jsonl` is absent, and the transcript says it is. Alice then sends bob a request with the ask id `I-0`. That id is a placeholder in the shim's required format (`I-<n>`) and not a real ask. The shim refuses with `ask "I-0" is not recorded in asks.jsonl; nothing sent`, and the same line ends with `audit: recorded agent.audit seq 1 on cluster scratch`.

`audit_lookup` on that sequence returns the stored record: `outcome` is `refused`, `stage` is `validate`, the `refusal` field holds the same reason, and the `msg_id` ends in `-refused`. The record holds the envelope as sent, including its text. So the refusal is audited even though nothing was published to bob.

## What it does not show

The shim checks the ask id against a file of recorded asks. It does not read a message's text for a claim of authority, and nothing here checks one. Director's own design note says as much: nothing enforces that rule until receivers refuse content-borne authority (`sim/design/authority-never-in-content.md` at commit `3a32e34be1570529c00419c34d6ecc6cfcb0805a`). In the refusal field of the transcript the quotes print with a doubled backslash, an effect of how the capture script decodes the reply, not of the shim.
