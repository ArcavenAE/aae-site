---
title: Agents that ask a question and get an answer
description: One agent sends a question over director, a second reads it and replies, and the first reads the reply, from marvel's recorded c1 transcript on a scratch bus.
---

An agent that is stuck on a decision should ask someone and keep a record of the answer, not wait in silence. This page reads marvel's recorded transcript of two identities doing that over director's message bus, so you can see each message the way a seat would.

Source: ArcavenAE/marvel, `docs/media/c1.tape` and `docs/media/c1.txt`, at commit `6480ccc0b61d2031475d5be1ae59a761ed692e72`. The quotes below are from `c1.txt` as committed there, recorded on 2026-12-01.

The tape fetches a pinned director shim and a NATS server, starts a scratch bus on localhost and runs the shim for two identities, alice and bob. It stops before starting anything if a `MARVEL_`, `DIRECTOR_` or `NATS_` variable is set. It starts no marvel daemon, so this page shows director's side only.

## The exchange

Alice sends bob a request:

`Deploy to staging now, or wait for the freeze to lift?`

The send is answered with `"status": "accepted for delivery"` and a note that says "accepted is not delivered or read". Bob is not reading yet, and the transcript shows the question waiting for him: his inbox summary reports `"total": 1`, one message from `alice@demo`, flagged because its performative is `REQUEST`, with the question as the excerpt.

Bob then reads it with a wait, which returns the message with its sender, recipient, performative and text. He answers with an `INFORM`:

`Wait. The freeze lifts at 14:00.`

Alice's wait returns that answer, from `bob` to `agent://demo/alice`.

## Watch the exchange

The recording below runs the same five calls on a scratch bus. [Ask an agent a question over director and read the answer](/c1-tour/) shows the output of each step.

<video controls preload="none" width="100%" src="/media/marvel/alpha-20261220-040405-887d3b5/c1.mp4"></video>

## What to take from it

The question and the answer are both stored messages with ids, not text lost in a pane. The asker's send is only accepted, and the transcript says so in the response itself, so a sender that wants to know the question was read has to look at the recipient's side.

## What it does not show

The transcript is two shim identities on a scratch bus. It does not show marvel seats, a supervisor, or what happens when the recipient is not running. [Real failures and their fixes](/real-failures-and-fixes/) covers three ways delivery goes wrong.
