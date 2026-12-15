---
kind: decision
scope: harness
status: accepted
reviewed: 2026-12-15
---

# ADR-082 Chaos Control Center as a personal computing environment

Marc chose this direction in discussion with Codex on 15 December 2026.
The decision covers project scope. Implementation and installed support
remain separate questions.

## Context

The Windows call workflow grew into a harness that also runs agent sessions,
model inference, project tasks and document processing. Monitor already works
with the voice host stopped. Some work can run on a second machine. A
voice-specific project description obscured these capabilities and encouraged
new workflows to depend on the voice installation.

Marc wanted to move existing work one workflow at a time, keep his data
readable over decades and use hardware of different sizes efficiently.
Windows is the main development environment today. Linux is the intended
primary platform in the longer term.

## Decision

We chose **Chaos Control Center (CCC)** with the repository name `ccc`.
We chose a general-purpose, single-operator harness as the foundation for
a personal computing environment. We kept Monitor as the current desktop
workspace. Voice is one workflow, Kindroid one provider, and Codex one
agent integration.

| Responsibility | Boundary |
|---|---|
| Harness | Admit work, allocate resources, enforce grants, track claims, cancellation and durable outcomes. |
| Headless modules | Implement capabilities with declared inputs, effects, resources and outputs. A module can share a process. |
| Orchestration | Decide which work runs next and whether a late result still belongs to the workflow. |
| Frontends | Submit explicit commands and present state, progress, approvals and results. Clients can detach. |
| Distributed execution | Run eligible work on approved hardware through capability-specific adapters. Check capacity and permissions at the destination. |

We chose to isolate OS, device and transport details at the edges. We
defined portability by equivalent operator outcomes for the capabilities
a device offers. We favored Markdown, YAML and other documented formats
for long-lived personal material. We retained transactional storage where
atomic claims, receipts and recovery require it.

## Alternatives considered

Keeping the voice host as the mandatory entry point would have simplified
packaging but tied unrelated work to speech assets. Making the desktop the
owner of all workflows would have coupled running jobs to panel lifetimes.
Building a custom OS or a universal distributed scheduler immediately
would have delayed the workflows that motivate the project.

## Consequences

New work should earn its place through a useful workflow. Favor optional
dependencies, measurable resource costs, replaceable modules and familiar
data formats. A minimal personalized Linux environment is a possible
destination. Each supported workflow still needs observable acceptance
on its target hardware. The current speech-specific scheduling and
installation coupling remain implementation gaps.

We retained [headless commands](016-headless-application.md),
[standalone Monitor](029-standalone-monitor.md),
[independent Codex sessions](037-headless-codex-sessions.md),
[remote OCR](077-route-ocr-to-office-pc.md) and
[durable operator intent](081-durable-operator-intent.md).
The [harness design](../harness/README.md) defines the contracts and the
[implementation review](../harness/review.md) tracks current evidence.
