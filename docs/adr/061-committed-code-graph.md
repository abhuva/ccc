---
kind: decision
scope: harness
status: accepted
reviewed: 2026-12-14
---

# ADR-061 Index committed source for Code Graph

## Context

Marc requested a headless code index and a Monitor view for examining imports,
function relationships, and architecture findings. A commit supplies a stable
input for review and avoids revisiting files while the operator is editing.

## Decision

Resolve a local Git ref once and read the selected commit's tree and blobs.
Index Python in `src/voice_harness` and `tests` for the first implementation.
Parse each file independently and reuse facts for unchanged Git blobs.
Resolve relationships against the complete tree of each indexed commit.
Publish the graph, covering the whole selected scope, in one SQLite
transaction. Monitor owns one background build per checkout through a local
lease. It retains the last build status separately from snapshots and stops
accepting cancellation when publication starts. The same indexer runs without
Monitor through its CLI.

The panel defaults to a deterministic dependency layout with precomputed
routes on one canvas. The optional force-directed layout uses the same
nodes and edges. A browser worker computes positions from node IDs and
connections so layout work stays off the UI thread. Manual positions belong
to the current view and leave the indexed snapshot unchanged.

Focused graphs show a bounded neighborhood. Ordinary panel controls
provide search, source navigation, and paged relationship details. File
Explorer passes a path as a focus hint. The viewer reads source excerpts from
the indexed blob so the displayed lines match the selected graph.

## Consequences

The index is local to the checkout. The first implementation reports static
relationships, inferred receiver calls, and unresolved sites. The operator
can inspect direct import violations and cycles, compare commits, and review
private functions with no indexed callers. Source excerpts depend on the
local Git objects still being available.

## Offline fixtures

`test_code_graph.py` exercises committed-source isolation, blob reuse,
relinking unchanged callers, lexical resolution, findings, and cancellation.
`test_workspace.py` checks the **Dependencies** legend, switches to
**Force-directed**, zooms and uses **Fit**. It drags a module, opens its
committed import site from the moved arrow and checks that switching
layouts preserves the move until **Reset positions** restores the layout.

## Installed Windows acceptance

Open a known commit. Follow an import across the **Dependencies** columns,
then switch to **Force-directed**. Pan, zoom and drag the importing module.
Confirm the arrow opens the same source line in both layouts. Use **Fit**
and **Reset positions**, then compare with a second indexed commit.

[Code Graph operator guide](../operations.md#code-graph) ·
[ADR-039 File Explorer discovery](039-background-explorer-discovery.md)
