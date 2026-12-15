---
kind: decision
scope: linux-arm64
status: accepted
reviewed: 2026-12-05
---

# ADR-083 Run CCC natively on Armada

The Armada branch originally recorded this as ADR-061. The shared index
already assigns that number to the committed code graph.

## Context

Marc wants to use his Voice Harness workspace on a Retroid Pocket 6 while
booted into Armada. Its KDE desktop offers 854 by 480 logical pixels on
the internal touchscreen. The established Monitor opens at 1240 by 800
and several controls assume a mouse. The Windows host uses PowerShell and
Windows speech executables, while the workflow and Monitor socket already
have portable building blocks.

## Decision

We decided to keep the Python host, same-user Qt socket, and Trellis
workspace. Linux owns its launcher, process lifecycle, audio dependencies,
and native speech executables. Monitor has a handheld presentation with
a compact default and independently adjustable zoom. We use a user-scoped
installation on the bootc system and keep the Retroid's initial state
separate from Windows state.

Android Hannah, Remote Desktop, and a browser-only client can reach the
Windows host. A native Armada deployment gives the Retroid ownership of
its local workspace and process lifecycle. A separate touchscreen
application would duplicate session controls and the workspace contract.

## Consequences

The existing workflow and durable delivery rules apply on both systems.
Native audio and model workers need their own hardware acceptance. A working
input device is required for voice, and the current Armada build exposes
only playback monitors for its internal audio device. Optional remote phone
access needs verified proxy identity on Linux.

Related [ADR-016](016-headless-application.md),
[ADR-031](031-embedded-monitor-window.md), and
[ADR-049](049-authenticated-local-services.md).
