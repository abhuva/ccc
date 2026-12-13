---
kind: decision
scope: voice-harness
status: accepted
reviewed: 2026-12-13
---

# ADR-080 Manage Kin Tell at the report owner

## Context

Monitor can run on a different computer from the voice host. An operator
needs to inspect temporary context and change what is shared with Hannah
without moving the publisher's credentials or duplicating delivery state.

## Decision

The authenticated Monitor panel sends structured requests to one owner.
The default is local. Explicit Office PC routing uses a fixed SSH command
with request data on standard input. The owner selects the configured Kin,
checks revisions within the write transaction, and returns display data.
The panel cannot choose a remote command, a different Kin or a webhook.

Manual notes are scoped to that Kin and private by default. Source switches
can pause allowed producers. A producer's consent flag remains authoritative.
Both previews and publication use the same packing function. Manual sync
uses the publisher and its durable claim from [ADR-079](079-local-kindroid-intents.md).

## Consequences

An unavailable owner leaves the panel unavailable. A missing acknowledgment
blocks publication until the operator reconciles the claim. The previous
acknowledgment records what the App accepted and cannot prove that the Kin
still has the report. The panel exposes private observation text to the
authenticated operator. Keep Monitor and the SSH account private.
