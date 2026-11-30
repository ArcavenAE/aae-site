---
title: "Keep a Mac awake with a session marvel runs"
description: "Run a caffeinate session under marvel, read what pmset reports about power assertions through a kill, a suspend and a scale to zero, on macOS."
---

A Mac stays awake while something holds a power assertion. This page walks marvel running that something, a `caffeinate` session, and what `pmset` reports about it through a kill, a suspend and a scale to zero. It needs macOS, because it runs the real `/usr/bin/caffeinate` and reads `pmset`, which is only ever asked for its assertions. Each step shows what the command printed in the recorded tour.

marvel's tape for the recording says to run it on a Mac inside a scratch account or VM. Before step 1 it checks that no `MARVEL_` variable is set and starts its own daemon under a scratch `HOME` and `TMUX_TMPDIR`. The session holds the Mac awake until you scale the role to 0, so follow along only where that is acceptable, and unset every `MARVEL_` variable first. A `MARVEL_SOCKET` in the environment outranks the scratch `HOME`, so the steps would act on another daemon. See the [marvel repository](https://github.com/ArcavenAE/marvel) for the tour and its recording.

<video controls preload="none" width="100%" src="/media/marvel/alpha-20261130-001950-536322d/c3.mp4"></video>

If the recording does not play, the steps below show the same commands, with the output of the recorded transcript. The recording is also available as a [GIF](/media/marvel/alpha-20261130-001950-536322d/c3.gif).

## Step 1: Apply the keepawake manifest

One team with one role, `caffeinate`, which runs `/usr/bin/caffeinate`. See [marvel work](/reference/marvel_work/).

```text
$ marvel work examples/keepawake.toml
workspace/host ready
```

## Step 2: List the session

The session is running. See [marvel get](/reference/marvel_get/).

```text
$ marvel get sessions
WORKSPACE  TEAM       ROLE        GEN  AGENT NAME                 STATE    HEALTH   CTX%  ACTIVE%  LAST-ACTIVE  AGE  LLM
host       keepawake  caffeinate  1    keepawake-caffeinate-g1-0  running  unknown  -     -        -            3s   -
```

## Step 3: Read the power assertions

`pmset -g assertions` lists what holds the Mac awake. With the session up, `caffeinate` holds two assertions and `PreventSystemSleep` reads 1.

```text
$ pmset -g assertions
2026-11-29 23:11:07 +0000 
Assertion status system-wide:
   BackgroundTask                 0
   PreventDiskIdle                1
   ApplePushServiceTask           0
   UserIsActive                   1
   PreventUserIdleDisplaySleep    1
   SoftwareUpdateTask             0
   PreventSystemSleep             1
   ExternalMedia                  0
   PreventUserIdleSystemSleep     1
   NetworkClientActive            1
Listed by owning process:
   pid 3338(caffeinate): [0x000000c80001810f] 00:00:03 PreventUserIdleSystemSleep named: "caffeinate command-line tool"  
	Details: caffeinate asserting forever
	Localized=THE CAFFEINATE TOOL IS PREVENTING SLEEP.
   pid 3338(caffeinate): [0x000000c800078110] 00:00:03 PreventSystemSleep named: "caffeinate command-line tool"  
	Details: caffeinate asserting forever
	Localized=THE CAFFEINATE TOOL IS PREVENTING SLEEP.
   (9 assertions held by other processes are not shown)
```

## Step 4: End the session by hand

Kill the session. The role restarts it. See [marvel kill](/reference/marvel_kill/).

```text
$ marvel kill host/keepawake-caffeinate-g1-0
session/host/keepawake-caffeinate-g1-0 killed (socket <scratch-socket>)
```

## Step 5: List the session again

The session is running again, with a short age. See [marvel get](/reference/marvel_get/).

```text
$ marvel get sessions
WORKSPACE  TEAM       ROLE        GEN  AGENT NAME                 STATE    HEALTH   CTX%  ACTIVE%  LAST-ACTIVE  AGE  LLM
host       keepawake  caffeinate  1    keepawake-caffeinate-g1-0  running  unknown  -     -        -            5s   -
```

## Step 6: Read the assertions again

The assertions are held again, by a new `caffeinate` process.

```text
$ pmset -g assertions
2026-11-29 23:11:13 +0000 
Assertion status system-wide:
   BackgroundTask                 0
   PreventDiskIdle                1
   ApplePushServiceTask           0
   UserIsActive                   1
   PreventUserIdleDisplaySleep    1
   SoftwareUpdateTask             0
   PreventSystemSleep             1
   ExternalMedia                  0
   PreventUserIdleSystemSleep     1
   NetworkClientActive            1
Listed by owning process:
   pid 3497(caffeinate): [0x000000cc00018114] 00:00:05 PreventUserIdleSystemSleep named: "caffeinate command-line tool"  
	Details: caffeinate asserting forever
	Localized=THE CAFFEINATE TOOL IS PREVENTING SLEEP.
   pid 3497(caffeinate): [0x000000cc00078115] 00:00:05 PreventSystemSleep named: "caffeinate command-line tool"  
	Details: caffeinate asserting forever
	Localized=THE CAFFEINATE TOOL IS PREVENTING SLEEP.
   (9 assertions held by other processes are not shown)
```

## Step 7: Suspend the cluster

Freeze the seat processes of the cluster. See [marvel suspend](/reference/marvel_suspend/).

```text
$ marvel suspend --yes
cluster: suspended (2 seat processes frozen)
```

## Step 8: Read the assertions while suspended

The `caffeinate` assertions are still listed while the cluster is suspended.

```text
$ pmset -g assertions
2026-11-29 23:11:14 +0000 
Assertion status system-wide:
   BackgroundTask                 0
   PreventDiskIdle                1
   ApplePushServiceTask           0
   UserIsActive                   1
   PreventUserIdleDisplaySleep    1
   SoftwareUpdateTask             0
   PreventSystemSleep             1
   ExternalMedia                  0
   PreventUserIdleSystemSleep     1
   NetworkClientActive            1
Listed by owning process:
   pid 3497(caffeinate): [0x000000cc00018114] 00:00:06 PreventUserIdleSystemSleep named: "caffeinate command-line tool"  
	Details: caffeinate asserting forever
	Localized=THE CAFFEINATE TOOL IS PREVENTING SLEEP.
   pid 3497(caffeinate): [0x000000cc00078115] 00:00:06 PreventSystemSleep named: "caffeinate command-line tool"  
	Details: caffeinate asserting forever
	Localized=THE CAFFEINATE TOOL IS PREVENTING SLEEP.
   (9 assertions held by other processes are not shown)
```

## Step 9: Resume the cluster

Thaw the seat processes. See [marvel resume](/reference/marvel_resume/).

```text
$ marvel resume
cluster: resumed
```

## Step 10: List the session after the resume

The session is running. See [marvel get](/reference/marvel_get/).

```text
$ marvel get sessions
WORKSPACE  TEAM       ROLE        GEN  AGENT NAME                 STATE    HEALTH   CTX%  ACTIVE%  LAST-ACTIVE  AGE  LLM
host       keepawake  caffeinate  1    keepawake-caffeinate-g1-0  running  unknown  -     -        -            10s  -
```

## Step 11: Scale the role to zero

Scale the role to 0 replicas so the Mac may sleep. marvel first gives the seat a handoff window of about five minutes. See [marvel scale](/reference/marvel_scale/).

```text
$ marvel scale host/keepawake --role caffeinate --replicas 0
team/host/keepawake role/caffeinate scaled to 0 replicas (socket <scratch-socket>)
```

## Step 12: Read the assertions after the scale

The `caffeinate` assertions are gone from the list and `PreventSystemSleep` reads 0. Other processes on the Mac may still hold assertions of their own.

```text
$ pmset -g assertions
2026-11-29 23:16:23 +0000 
Assertion status system-wide:
   BackgroundTask                 0
   PreventDiskIdle                1
   ApplePushServiceTask           0
   UserIsActive                   1
   PreventUserIdleDisplaySleep    1
   SoftwareUpdateTask             0
   PreventSystemSleep             0
   ExternalMedia                  0
   PreventUserIdleSystemSleep     1
   NetworkClientActive            1
Listed by owning process:
   (9 assertions held by other processes are not shown)
```

## Exit

These steps end with the role at 0 replicas. `marvel stop --teardown` stops the daemon and deletes every session it recorded, not only the tour's, so run it only against the daemon you started for the tour. See [marvel stop](/reference/marvel_stop/).

```sh
marvel stop --teardown
```

The step output was copied from `docs/media/c3.txt` at marvel commit `0d8a9ebc`.
