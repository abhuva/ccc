---
kind: decision
scope: voice-harness
status: accepted
reviewed: 2026-12-13
---

# ADR-081 Bind operator intent to durable work and receipts

## Context

A queued task could change from a report to a patch before selection. Session
settings could change between composing and sending. A lost acknowledgement
could leave a client unsure whether to resubmit. An accepted Stop request
does not establish that a remote model has released its resources.

## Decision

* The task store binds Run to the resulting revision, kind, project and rules.
  The runner compares that approval while selecting work. Unverifiable manual
  requests require another operator decision. A planning model supplies brief
  fields and dependency proposals. It cannot grant an execution permission.
* A client presents the destination revision that it displayed. The application
  verifies it under the same lock as turn admission. A submission ID binds one
  client identity, session and message to one durable turn. Repeating that
  request reads the receipt even after a profile change. It never authorizes
  another provider POST. A delivery check identifies the reviewed turn.
* Local Codex dispatch and cloud access are separate decisions. A targeted
  subscription request consumes one dispatch with an explicit input grant.
  In-process admission counters apply to dispatches. Provider tokens and
  invoices remain outside this accounting. Configuring a partial remote
  budget fails closed.
* The harness retains a single foreground operation and serializes local
  background model work. Transport-only workers with zero model reservations
  may own one lane per remote node, with nine total background slots. Tasks
  can schedule a report while one plan or patch is active. The destination
  worker independently checks its actual resources. No distributed memory
  quota is implied.
* A remote model dispatch saves the parent, ticket, node, turn, capability
  and deadline before sending input. The host checks returned identities.
  An ambiguous stop survives restart until explicitly reconciled. Office
  review binds receipts to an enrolled caller address. Codex stores the
  terminal answer separately from progress intended for display.
* The native Monitor launches a same-user workspace service for indexing,
  conversions and notebook transfers. It keeps file selection and rendered
  previews in the client. A durable job record allows reconnection. Service
  death interrupts work and cannot authorize resubmission.
* Task document publication uses a separate file lock and revision tokens.
  SQLite commits changes before file generation. A newer token survives
  concurrent publication. The headless workflow is independent of Qt file
  locks. Hermes uses injected transport, timers, storage writes and locks.

## Consequences

Upgrade callers and services together. Check ambiguous effects at the source.
Keep historical evidence when ownership is missing. The maintenance command
requires an exact worker ticket to record a manual check and preserves graph
snapshots in a private backup before trimming. Operator instructions and
separate installed acceptance are in [Setup and operation](../operations.md).
