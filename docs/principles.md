---
title: Principles
description: How CCC chooses boundaries, preserves data and budgets work.
kind: design
scope: ccc
status: target
reviewed: 2026-12-15
---

# Principles for CCC workflows

Start with a task the operator can complete. Describe its inputs, observable
result, possible effects and recovery after interruption. Prefer the
smallest change that makes a real migration possible. Introduce a process
only for a concrete isolation, supervision or replacement need.

## Who decides

Under [ADR-082](adr/082-personal-computing-environment.md) the **harness**
admits work, checks grants, allocates resources and records claims,
cancellation and outcomes. **Headless modules** implement bounded
capabilities. **Orchestration** orders steps and accepts or rejects a late
result by workflow, turn and job identity. **Frontends** request work and
present progress, approvals and results. **Distributed execution** uses a
specific adapter for an approved destination that checks capacity and
permissions again.

Keep authority with the operator. Bind actions to the approved revision
and inputs. A model can propose a step. Cloud access, sending and persistent
changes each need the appropriate grant. Use a receipt to recover an
uncertain effect. Never infer cancellation from a lost connection.

## What survives

| Material | Authority and recovery |
|---|---|
| Notes, YAML frontmatter, attachments and `.base` definitions | Back up the folder tree. Export by copying it with relative paths intact. Preserve unknown fields, Unicode, comments, formatting and links. Check for concurrent edits before saving. |
| Search indexes, thumbnails, previews and caches | Rebuild from source and the matching configuration. Keep edited exports as originals if they contain new work. |
| Session history, approvals, delivery claims, receipts and pending work | Back up the owning service's private records consistently. Follow the [session backup procedure](operations.md#session-storage-and-backup). A text export cannot restore transaction state. Reconcile outstanding effects before resuming. |

Prefer documented text formats for long-lived knowledge. Test an external
edit and a fresh index before adopting a format. Keep versioned references
and provenance for shared results. Migrate one workflow at a time without
bulk conversion of vaults or databases.

## What a capability costs

Measure idle footprint, cold startup, warm reuse and active peaks separately.
Record resident RAM and VRAM, incremental job demand, latency and uncertainty
on each machine. Keep dependencies optional where practical. Load large
assets on demand and release them at safe boundaries. Protect interactive
work and voice reservations before admitting background work. Priority
alone enforces no quota.

Isolate OS, transport and device details in adapters. Verify the same
operator outcome on every supported platform, including cancellation,
reconnection, stale results and replacement. Record limits and outstanding
hardware checks in the [review](harness/review.md). See the [vision](vision.md)
and [design](harness/README.md) for the longer-term target.
