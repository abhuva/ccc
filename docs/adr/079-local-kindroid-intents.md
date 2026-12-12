---
kind: decision
scope: voice-harness
status: accepted
reviewed: 2026-12-12
---

# ADR-079 Execute live Kindroid intents locally

## Context

Marc uses Kindroid through the harness. A confirmation in the provider UI for
each service request interrupts the call. Marc supplied two examples of the
plain-text `kr_action` representation returned by that API.

## Decision

Use intent-only cloud Apps for this route. Keep the existing action schemas,
personal task owner and phone alarm owner. The connector separates prose and
intent before playback. The transcript retains the proposed call as inspectable
metadata separate from spoken text, model history and the execution receipt.
The exchange admits one complete intent per successful
live turn. The local operator grants specific actions for a selected Kin and
chooses the service origins. Treat the envelope as untrusted text. Anyone who
can influence the model may induce a request within that grant.

The host first saves provider delivery and turn completion. It commits a unique
local claim before any tool effect. A separate system receipt persists the
outcome. Interruption before a claim can lose an intent. Replaying a reply
cannot recover it or repeat a mutation. Check uncertain outcomes at the owner.

An optional, independent publisher combines explicitly shareable observations
into temporary reports. A signed inbound delivery lets an App replace generic
`kin tell` slots. Short-lived observations can cause a whole slot to expire
early. The next publication can restore still-valid entries. A webhook receipt
confirms the App accepted the batch, without guaranteeing model attention.
Local execution and the original conversation never wait for this webhook.

## Consequences

The harness can use loopback or private service listeners without a public
Funnel. A native Kindroid chat alone cannot execute local intents. Existing
network Apps and intent-only versions must never both own an action. A
provider format change can disable extraction. Acceptance of that format,
unattended App runs, and subsequent API context remains a separate live check.

Related [ADR-066](066-kindroid-history-refresh.md),
[ADR-075](075-local-hannah-tasks.md), [ADR-076](076-phone-owned-hannah-alarms.md)
and [operator acceptance](../hannah-tools.md).
