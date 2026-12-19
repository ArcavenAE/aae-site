---
title: "Honest limits: rotating a seat on age"
description: When marvel replaces a seat after a maximum age and when it cannot, from marvel's feature matrix and two of its findings.
---

A skeptical operator asks whether rotation will always work, and the useful answer names the cases where it does not. marvel's feature matrix marks max-age rotation as working in full for one harness and `partial` for two, and says why. This page reads that evidence.

Source: ArcavenAE/marvel, `docs/feature-matrix.md`, `_kos/findings/finding-064-composer-contract-three-harnesses.md` and `_kos/findings/finding-067-max-age-assumes-a-seat-that-can-write.md`, at commit `6480ccc0b61d2031475d5be1ae59a761ed692e72`. The matrix states its own currency as main at commit `5d22165`, so a later build may differ.

## What max age does

Max age never shifts a seat by itself. At the threshold marvel sends the seat a request to write a handoff. It shifts only when the role declares a handoff file and the last line of that file equals the role's marker. The matrix adds two limits: the trigger is refused at apply for headless roles, and it has a 15 minute floor.

## Where it is partial

| Harness | Max-age rotation | Why |
|---|---|---|
| claude | yes | the request is typed and the code has no harness branch; no finding measures a claude seat writing the marker end to end |
| codex | partial | the request is typed, but the seat may be unable to write the marker file (codex at read-only) |
| opencode | partial | the same limit |
| forestage, simulator, generic, goose | unknown | no measurement |

The request typing was measured for claude, codex and opencode in finding-064: submit is a bracketed paste followed by Enter, and a literal newline typed into codex or opencode stays in the draft.

## The repeating handoff-missing

Finding-067 states the gap. If a seat cannot write a file, max age ends in no shift. With no marker by the end of the handoff window, or no declared file, marvel escalates `shift.handoff-missing` to the team's supervisor and leaves the seat running. The escalation repeats once per handoff window, five minutes by default, while it stands, and stays until a person shifts or stops the seat.

The finding lists the seats this affects: a codex seat run read-only, crush, opencode with no prompt surface, and a supervisor under a contract that forbids it to write. It records two options, neither decided: validate at apply that a role with max age declares a handoff path, or document the precondition beside `handoff` in the manifest reference. It also records the operator's decision to exclude such seats from max age, which settles the deployment while the design gap stays.

## What remains unmeasured

The matrix lists as open that max-age rotation and handoff put have no measurement for forestage, simulator and generic, and that no one has measured a claude seat writing the marker with the shift following. It also says delivering the escalation over the bus is design only, since today it reaches the supervisor as an in-memory event.
