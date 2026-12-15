---
title: Vision
description: Everyday work in Chaos Control Center today and the longer-term Linux direction.
kind: design
scope: ccc
status: target
reviewed: 2026-12-15
---

# One workspace across machines

Marc uses Chaos Control Center for conversations and local model work.
Most of those workflows have moved here. On Windows, [Monitor](operations.md#monitor)
can also browse folders and index committed code while the voice host is
stopped. The Codex service on the chosen machine keeps its own session.
A phone can join a conversation. An approved workstation can run a model
too large for the laptop. Each route needs its own setup and acceptance.

## The next migration

Consider an invented river survey. Cedar Club coordinates volunteers and
North Quay Trust funds equipment. Keep a project note, a proposal draft
and the two organization records in a folder. Link the proposal to both
records with relative paths. Put the funding deadline in YAML frontmatter.
Use [Bases](operations.md#bases) to find upcoming deadlines, then revise
the proposal in an external editor.

The next milestone for project management, funding applications and
administration is to prove that round trip across real tools. Can a new
index find the changed deadline? Can a scoped assistant review just the
proposal? Who authorizes submission? The operator must retain control of
external actions. These are acceptance questions for future work. Existing
[compatibility limits](bases-parity.md) still apply.

## Longer term

The goal is a main workspace that can follow Marc between machines.
A handheld might present approvals, a small ARM node might host a queue,
and a graphics workstation might load a large model. Each device should
offer only the capabilities it can reliably support.

Linux is the intended future primary platform. A minimal personalized Linux
environment or OS is one possible outcome. Windows remains the primary
development platform. Headless checks on Linux establish only the tested
contracts. Desktop, audio, graphics and ARM support each need evidence on
the target hardware. No kernel, distribution or shell replacement is
planned for this stage.

[Decision](adr/082-personal-computing-environment.md) · [Principles](principles.md) · [Implementation review](harness/review.md)
