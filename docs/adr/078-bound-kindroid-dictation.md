---
kind: decision
scope: voice-harness
status: accepted
reviewed: 2026-12-11
---

# ADR-078 Bound Kindroid dictation to one message

## Context

On 2026-12-11 Marc reported that Kindroid rejected a 5,980-byte dictated turn.
The host had sent the whole transcript in one request. Office PC had accepted
a 3,927-byte voice turn. Kindroid's public API gives no input ceiling and
generates a reply with each one-to-one send.

## Decision

We set a conservative budget of 3,800 UTF-8 bytes for a Kindroid voice turn.
The host counts the recorded text as recognition completes. It warns once
with a short tone and a recording status when the remaining budget is
approximately five seconds of speech at the recent pace. At the limit the
host finishes the turn, using a word boundary when possible, and sends the
captured prefix through the existing single-turn delivery path. A hands-free
caller must pause before starting another turn.

## Alternatives considered

Multiple one-to-one requests would create intermediate replies in the same
conversation. Group-chat endpoints separate sending from generation and
require a group chat. A fixed recording duration would allow different
amounts of text depending on how quickly the caller speaks.

## Consequences

The warning time varies with speech rate and decoder latency. The limit
applies to dictated Kindroid turns. Tests use synthetic audio to check the
warning, cutoff, and next-turn pause. Installed handset acceptance is
recorded separately.

Related [ADR-020 Phone turn recovery and replay](020-phone-delivery-and-replay.md)
and [ADR-070 Measure the hands-free finish pause](070-finish-after-last-speech.md).
