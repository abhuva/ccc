---
kind: decision
scope: harness
status: accepted
reviewed: 2026-12-15
---

# ADR-084 Report installed releases and switch code explicitly

## Context

A separately distributed Android build used a version code that the Git
history did not record. A successful worker probe also gave no indication
of which implementation was running.

## Decision

Keep Python and Android release identifiers and the worker and Monitor
protocol numbers in one packaged manifest. Report the versions loaded at
process startup through the existing authenticated exchanges. Compare each
worker with its host. Treat missing version metadata as unknown and reject
an incompatible protocol before using offers or cached capacity.

An operator selects a trusted local commit or checksummed source package.
Preview first. Store a local recovery receipt before activating the code.
Keep credentials, state, model stores and service control outside the updater.
Use a private backup for the previous package and retain Git history for
checkout deployments. Reject local edits instead of resetting a checkout.

## Alternatives and consequences

Version equality on every node would prevent compatible rolling updates.
An automatic remote installer would require a new authority to modify code.
The chosen workflow keeps that authority with the local operator. It needs
an explicit service restart and a post-update check. A code rollback cannot
reverse a data migration or an external action.
