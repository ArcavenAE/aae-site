---
title: "Ask an agent a question over director and read the answer"
description: "Two identities on a scratch bus: one sends a question, the other finds it in an inbox summary, reads it and replies, with the director-mcp shim."
---

An agent that is stuck on a decision can ask another and keep the answer as a stored message. This page walks two identities, alice and bob, doing that over director's bus with the [director-mcp shim](/director-shim/): alice sends a question, bob finds it in his inbox, reads it and replies, and alice reads the reply. Each step shows what the command printed in the recorded tour.

marvel's tape for the recording says to run it on linux amd64, inside a scratch container or VM. It fetches a pinned shim, nats-server and the nats CLI, starts a scratch bus on localhost and runs the shim for each identity in turn. It checks that no `MARVEL_`, `DIRECTOR_` or `NATS_` variable is set and uses a fresh `HOME` and bus directory, so it cannot reach a live bus. It starts no marvel daemon. See the [marvel repository](https://github.com/ArcavenAE/marvel) for the tour and its recording.

<video controls preload="none" width="100%" src="/media/marvel/alpha-20261220-040405-887d3b5/c1.mp4"></video>

If the recording does not play, the steps below show the same commands, with the output of the recorded transcript. The recording is also available as a [GIF](/media/marvel/alpha-20261220-040405-887d3b5/c1.gif).

## Step 1: Alice sends the question

Alice sends bob a `REQUEST`. The reply says `accepted for delivery`, and its note says that is not the same as delivered or read.

```text
$ mcp alice send_message '{"to":"agent://demo/bob","workspace":"demo","cold":true,"performative":"REQUEST","text":"Deploy to staging now, or wait for the freeze to lift?"}'
{
  "cold": "no consumer filters this subject yet: the message is stored and stays unread until a seat's durable filters it",
  "message_id": "01M8RSG0QA1DF5PB0MZXC506B5",
  "note": "accepted is not delivered or read; the recipient reports those (R-08)",
  "sequence": 1,
  "status": "accepted for delivery",
  "stream": "AGENT_INBOX",
  "tier": "local"
}
shim exit: 0
```

## Step 2: Bob's inbox summary

Bob's inbox holds one message, from alice, flagged because its performative is `REQUEST`.

```text
$ mcp bob inbox_summary '{}' summary
  "summary": {
    "total": 1,
    "by_sender": {
      "alice@demo": 1
    },
    "by_performative": {
      "REQUEST": 1
    },
    "flagged": [
      {
        "tier": "local",
        "sequence": 1,
        "message_id": "01M8RSG0QA1DF5PB0MZXC506B5",
        "sender": "alice@demo",
        "performative": "REQUEST",
        "reasons": [
          "performative REQUEST"
        ],
        "excerpt": "Deploy to staging now, or wait for the freeze to lift?"
      }
    ],
    "sequences": {
      "local": [
        1
      ]
    }
  }
shim exit: 0
```

## Step 3: Bob reads the question

A wait on bob's inbox returns the message with its sender, recipient, performative and text.

```text
$ mcp bob wait_for_message '{"max":1}'
{
  "message": {
    "schema_version": 1,
    "message_id": "01M8RSG0QA1DF5PB0MZXC506B5",
    "conversation_id": "cid-01M8RSG0QA1DF5PB0MZXC506B5",
    "sender": {
      "agent_id": "alice",
      "workspace": "demo",
      "instance": "01M8RSG0AQF6B8N3MM1QGV3M5H",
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
    "sent_at": "2026-12-01T12:32:55Z",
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

## Step 4: Bob answers

Bob sends alice an `INFORM` with the answer.

```text
$ mcp bob send_message '{"to":"agent://demo/alice","workspace":"demo","cold":true,"performative":"INFORM","text":"Wait. The freeze lifts at 14:00."}'
{
  "message_id": "01M8RSG4AY6TD4JNDHK553628K",
  "note": "accepted is not delivered or read; the recipient reports those (R-08)",
  "sequence": 2,
  "status": "accepted for delivery",
  "stream": "AGENT_INBOX",
  "tier": "local"
}
shim exit: 0
```

## Step 5: Alice reads the answer

A wait on alice's inbox returns bob's reply.

```text
$ mcp alice wait_for_message '{"max":1}'
{
  "message": {
    "schema_version": 1,
    "message_id": "01M8RSG4AY6TD4JNDHK553628K",
    "conversation_id": "cid-01M8RSG4AY6TD4JNDHK553628K",
    "sender": {
      "agent_id": "bob",
      "workspace": "demo",
      "instance": "01M8RSG3YBGZ4KENAQE63D5K67",
      "principal": null
    },
    "recipient": {
      "address": "agent://demo/alice"
    },
    "performative": "INFORM",
    "content": {
      "type": "text",
      "data": "Wait. The freeze lifts at 14:00."
    },
    "sent_at": "2026-12-01T12:32:59Z",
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

## What the recording does not show

The recording is two shim identities on a scratch bus. It starts no marvel daemon, so it shows no marvel seat, no supervisor and no agent that thinks: alice and bob are names the shim is run as, one call at a time.

Both sends set `cold`, and the reply to the first carries the note "no consumer filters this subject yet: the message is stored and stays unread until a seat's durable filters it". The recording shows the question waiting before bob starts, but not a recipient that stays unavailable, a send that is refused or a delivery that fails. [Real failures of director, as its own findings record them](/real-failures-and-fixes/) covers how delivery goes wrong.

The tape runs once, on linux amd64 with pinned tools, so the message ids and timestamps in the steps change on every run, and nothing here says how the bus behaves under load.

## Exit

These steps start no marvel daemon, so there is nothing for `marvel stop` to stop. The tape ends by stopping its scratch bus with `director-tape-bus stop`, which the recording does not show. Do not point the shim at a bus you use for real work; the tape refuses to start when a `MARVEL_`, `DIRECTOR_` or `NATS_` variable is set.

The step output was copied from `docs/media/c1.txt` at marvel commit `887d3b59`.
