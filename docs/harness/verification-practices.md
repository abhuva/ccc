---
title: Verification practices for CCC
description: Lauren Tan's verification techniques and how they apply to the harness.
kind: assessment
scope: harness
status: proposal
reviewed: 2026-12-15
---

# Verification practices for CCC

<a id="verification-practices-for-voice-harness"></a>

Lauren Tan's *All Code Is Slop (Except Mine)* describes how the Grok Bot team
makes coding-agent work easier to trust. Repeated mistakes become API
constraints or executable checks. Agents exercise the running app and produce
evidence a reviewer can inspect. Runtime tests, model checking, and proofs
answer different questions about the result. Tan reports roughly 11,000
production PRs in one month and a revert rate around 0.5%. Reverts measure
rollbacks, and defects fixed in later PRs can fall outside that count.
[Talk and transcript](https://ai.engineer/talks/O_zcc6Xl12g-all-code-is-slop-except-mine)

## The techniques on the slide

At 12:30, Tan argues that coding agents reduce the work required to write and
maintain established verification techniques. The slide redraws Cindy
Sridharan's chart. These are all 42 entries in screen order. Monitoring
appears in both Release and Post Release.
[Video at 12:30](https://www.youtube.com/watch?v=O_zcc6Xl12g&t=750s) ·
[Timestamped frames](https://shared.btbytes.com/2026/all-code-is-slop-except-mine.html#s34) ·
[Sridharan's post](https://x.com/copyconstruct/status/2118539184654938154)

![Slide showing pre-production, deploy, release, and post-release verification techniques](lauren-tan-slide-12m30s.jpg)

| Phase | On-screen techniques |
|---|---|
| Pre-production | Unit tests, Functional tests, Component tests, Fuzz tests, Property based tests, Formal verification, Static analysis, Mutation tests, Coverage tests, Benchmark tests, Contract tests, Lint tests, Acceptance tests, Regression tests, Smoke tests, Usability tests, UI/UX tests, Penetration tests, Threat modeling, Performance tests |
| Deploy | Integration tests, Tap compare, Load tests, Shadowing, Config tests, Soak tests |
| Release | Canarying, Monitoring, Traffic shaping, Feature flagging, Exception tracking |
| Post Release | Teeing, Profiling, Logs/events, Chaos testing, Monitoring, A/B tests, Tracing, Dynamic exploration, Real user monitoring, Auditing, Oncall experience |

Tap compare compares responses from old and new implementations given the
same requests. Shadowing mirrors traffic to a candidate while the active
version still serves users. Teeing can duplicate traffic to an instrumented
instance for diagnosis. Soak tests look for degradation over sustained load.
For CCC, a local comparison can feed the same synthetic PCM or
fixture request to two adapters and compare contract outcomes. Provider
delivery uses a single authorized path.
[Testing in Production, the Safe Way](https://copyconstruct.medium.com/testing-in-production-the-safe-way-18ca102d0ef1)

## Tools from the talk

| Tool | How it was used | Source |
|---|---|---|
| pstack | Tan's Cursor plugin includes skills to create and maintain repo-local runtime and formal verification. Its statechart skill makes modeled user transitions and counterexamples readable for review. | [Plugin](https://github.com/cursor/plugins/tree/main/pstack) · [Runtime skill](https://github.com/cursor/plugins/blob/main/pstack/skills/create-verification-skill/SKILL.md) · [Formal skill](https://github.com/cursor/plugins/blob/main/pstack/skills/create-formal-verification-skill/SKILL.md) · [Statechart](https://github.com/cursor/plugins/blob/main/pstack/skills/statechart/SKILL.md) |
| Feature map and app-driving CLI | The map records how a user reaches features and what demonstrates success. The CLI drives the running Electron app and captures evidence. The public fictional example documents the interface and map. Its driver implementation is omitted. | [10:37 demo](https://www.youtube.com/watch?v=O_zcc6Xl12g&t=637s) · [Tan's example](https://github.com/poteto/verification-skill-example) · [Chrome DevTools Protocol](https://github.com/ChromeDevTools/devtools-protocol) |
| Dune | Grok Bot's internal Electron client framework encodes constraints such as feature organization, separated main and renderer imports, and restricted use of React effects. The talk describes its design. | [4:58 demo](https://www.youtube.com/watch?v=O_zcc6Xl12g&t=298s) |
| TLA+ and Lean | The team modeled cross-device notification flows with TLA+ and used Lean to check properties of its custom list virtualization algorithm. | [10:49 demo](https://www.youtube.com/watch?v=O_zcc6Xl12g&t=649s) · [TLA+ tools](https://github.com/tlaplus/tlaplus) · [Lean 4](https://github.com/leanprover/lean4) |
| Bombadil | Antithesis's property-based UI test tool explores action sequences and checks invariants. The team used it to find UI bugs. | [11:34 demo](https://www.youtube.com/watch?v=O_zcc6Xl12g&t=694s) · [Bombadil](https://github.com/antithesishq/bombadil) |
| Grok Bot and Cursor Projects | The release routine triggers app exploration and coordinates fixes through PRs. Tan illustrates the workflow with its release report. | [16:18 demo](https://www.youtube.com/watch?v=O_zcc6Xl12g&t=978s) |

## How CCC compares

<a id="how-voice-harness-compares"></a>

The **Harness contracts** workflow runs headless checks on Windows and
Linux, a Windows offline suite with native Monitor groups, and an Android
alarm emulator fixture. Physical devices, enrolled workers and live providers
need [separate acceptance](../operations.md#verification).

| Area | Existing evidence | Weakness or open question |
|---|---|---|
| Enforceable boundaries | CI runs [Code Graph](../operations.md#code-graph) against the committed tree. It fails on import cycles, forbidden core dependencies and incomplete core coverage. | Static imports cannot establish runtime behavior. Check the operator workflow when replacing an adapter. |
| Recovery and authorization | Fixtures cover a provider confirmation surviving a restart before claim cleanup, phone receipt deduplication, stale results scoped to their originating call, and a lost worker response reusing a job. [Durable receipts](../adr/050-durable-session-receipts.md) · [Worker job ownership](../adr/049-authenticated-local-services.md) | Those scenarios give good starting points for checking more event orders. Compose stop, restart, duplicate submission, and late completion around one durable transition and verify the resulting ownership and visible status. |
| Capability replacement | The delayed-result fixture runs a local connector during a call and checks that a later turn uses a scoped result once. Routing fixtures exercise local and remote capability adapters and response recovery. [Scoped work](../adr/004-scoped-work.md) · [Model placement](../adr/017-tailnet-model-placement.md) | For a new adapter, run the same capability checks against both implementations and prove an operator journey through the new route. A useful contract includes cancellation, terminal status, and late-result behavior alongside the successful result. |
| Runtime evidence | The Windows suite runs Monitor, session and phone fixtures. The classic Monitor reconnect test checks missed stages and cancellation. | Verify continuity through the Trellis controls, including durable completion and release of the foreground slot. |
| Resources and performance | Admission and profiling distinguish reservations from observations, and fixtures exercise foreground priority and cold versus warm memory. [Resource design](README.md#resource-policy) · [Shared GPU admission](../adr/022-node-model-discovery.md) | The fixture evidence does not establish installed call latency under competing work. Establish a baseline on a named Windows host and model before setting a performance gate. |

## Next verification step

Use the [call and reconnect procedure](../operations.md#voice-and-phone-acceptance)
as the target for a synthetic Trellis test. The classic Monitor fixture
`test_monitor_reconnects_during_a_call_and_shows_stages_missed_while_closed`
in `test_monitor.py` already exercises the host connection. Extend the check
through the embedded panel. Assert one call identity, the current host stage,
a durable Stop outcome and successful admission of the next call.

Record the revision, fixture mode and a short sanitized stage trace. Keep
installed Windows results separate. See the [roadmap](verification-roadmap.md#verification-of-harness-workflows)
for delivery recovery and replacement checks.
