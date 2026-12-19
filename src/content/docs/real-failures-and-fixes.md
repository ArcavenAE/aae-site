---
title: Real failures of director, as its own findings record them
description: Three delivery failures director's maintainers wrote up, a deaf session, a result with no route back and an idle supervisor reading mail late, each with what was measured and what was not.
---

A message bus earns trust by its failure reports. director's repository keeps findings on delivery cases that went wrong in use, and three of them are worth reading before you rely on the bus: each says what was observed, how sure the author is, and what is still open. This page summarizes them and cites each by file.

Source: ArcavenAE/director, `_kos/findings/finding-007-deaf-session-reports-silence-as-normal.md`, `_kos/findings/finding-012-a-result-for-a-dead-seat-has-no-route-back.md` and `_kos/findings/finding-013-an-idle-supervisor-without-the-cue-reads-mail-hours-late.md`, at commit `3a32e34be1570529c00419c34d6ecc6cfcb0805a`.

## A session that went deaf and said nothing

Finding 007 reports that a session whose global durable is removed stops receiving permanently, keeps advertising itself as live, and reports the silence as normal. Every poll returns a null message with the note "no message within the window; this is silence, not failure", at the moment the session can never receive again.

The finding lines up what each surface says. The sender's send, the roster row, the liveness check and the stream all tell the truth, and only the recipient's silence is wrong, so nothing degrades and nothing reports a problem. The behavior was measured in an isolated rig. The finding names two presumptions behind the mechanism and promotes neither, and it states its direction without proposing a fix.

## A result with no route back

Finding 012 reports that mail follows an agent id and not a request. A supervisor asked for work that went to an author seat. The seat was replaced by a successor with a new id, and the result was sent to the old id, so the requester learned of it only because a restart message mentioned it.

The finding rates its own confidence as one live instance with the mechanism inferred from the addressing model, not tested on a scratch broker. It also records that the envelope has an optional expiry field that no tool sets and nothing reads, and that it does not establish whether the send was accepted or refused at the time.

## An idle supervisor reading mail hours late

Finding 013 measured three messages on one seat over one day. They were read after 4 hours 18 minutes, about 21 hours and about 15 hours. Each send had returned "accepted for delivery", and all three messages were waiting in order when the seat drained them, so nothing was lost.

The cause is that waiting for a message is a poll, and an idle Claude seat makes no calls until something else wakes it. The channel cue built for this case is opt-in at cast time, and the finding found 0 of 18 running shims with it set. The finding calls out the sender's blind spot: "accepted" was read as "in hand". It records no structural change yet and recommends that a supervisor that dispatches long work arm its own scheduled check.

## What the three share

Each finding separates what was measured from what was inferred, and none claims a fix. Read them in full for the evidence, and see [the director shim reference](/director-shim/) for the tools the bus exposes.
