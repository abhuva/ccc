---
title: Overview
description: Set up Monitor and see how voice, model workers, and coding sessions fit together.
kind: index
scope: ccc
status: current
reviewed: 2026-12-15
---

# Chaos Control Center

CCC brings local files, agent sessions, models and conversations into one
workspace. Read the [vision](vision.md) for what is moving here and the
[principles](principles.md) for how workflows share hardware and data.

Open **Start CCC.bat** on Windows. The workspace can browse files,
run Codex and manage imports while the voice host is stopped. For calls,
install the [speech bundle](operations.md#windows-bundle), click **Stopped**
to start the host, then choose a [session](operations.md#sessions-and-prompts)
and open **Chat → Kindroid Hannah**.

See [Armada on the Retroid Pocket 6](armada.md) for the native Linux handheld.

## Find a workflow

[Check releases, update and roll back](deployment.md) · [Retroid acceptance](armada.md#retroid-verification)

| Task | Guides |
|---|---|
| Set up Monitor | [Launch and connect](operations.md#monitor) · [Sidebar and Dock](operations.md#sidebar-navigation) · [Workspaces](operations.md#named-workspaces) · [Themes](operations.md#color-themes) |
| Talk or type | [Profiles](operations.md#reply-profiles) · [Call controls and delivery recovery](operations.md#during-a-call) · [Android](operations.md#use-kindroid-hannah-on-android) · [Browser phone](operations.md#browser-phone-calls) |
| Configure speech | [Memory](operations.md#memory-settings) · [Recognition](operations.md#fluid-speech-pro-on-vulkan) · [Voices and cloning](operations.md#tts-and-voice-cloning) |
| Use Hannah | [Tools and Kin Tell](hannah-tools.md) · [Personal tasks](operations.md#hannah-tasks) · [Phone alarms](hannah-alarms.md) |
| Plan and review work | [Inbox and Tasks](operations.md#task-planning) · [Code Graph](operations.md#code-graph) · [Office Pi review](operations.md#office-pi-review) |
| Run agents | [Codex](operations.md#codex-sessions) · [Reply during a turn](operations.md#reply-during-a-codex-turn) · [Isolated worktrees](operations.md#codex-tasks-in-isolated-worktrees) · [Skills](operations.md#agent-skills) · [Hermes](operations.md#hermes-chat) |
| Work with files | [Explorer and editors](operations.md#file-explorer) · [Bases](operations.md#bases) · [Compatibility](bases-parity.md) · [OCR](operations.md#ocr-a-pdf-or-image) · [Supernote](operations.md#import-a-supernote-notebook) |
| Open media | [Web Viewer](operations.md#web-viewer) · [Music Player](operations.md#music-player) |
| Run models and inspect activity | [Completion](operations.md#text-completion) · [JevOS](operations.md#jevos) · [Routing](operations.md#model-routing) · [Nodes](operations.md#nodes-and-activity) · [Processes](operations.md#processes) |
| Maintain an installation | [Upgrade](operations.md#upgrade-and-verification) · [Backup](operations.md#session-storage-and-backup) · [Remote stops](operations.md#private-state-and-remote-stops) · [Verification](operations.md#verification) |

## Licensing

See the [license map](https://github.com/abhuva/ccc/blob/main/LICENSE),
[third-party inventory](https://github.com/abhuva/ccc/blob/main/THIRD_PARTY.md)
and full [MPL 2.0](https://github.com/abhuva/ccc/blob/main/LICENSES/MPL-2.0.txt)
and [CC BY-SA 4.0](https://github.com/abhuva/ccc/blob/main/LICENSES/CC-BY-SA-4.0.txt)
texts. The combined frontend has unresolved distribution questions.

## How it works

- [Harness design](harness/README.md) explains how modules, workflows, resources,
  and saved results fit together. The [architecture diagrams](harness/diagrams.md)
  show the voice workflow and speech model lifetimes. The [implementation review](harness/review.md)
  compares that design with the desktop, phone, and worker implementations.
- [Verification practices](harness/verification-practices.md) summarizes Lauren
  Tan's talk and compares its techniques with the harness's current checks.
- [Safety practices for unattended agents](harness/agent-safety-practices.md)
  compares Lydia Hallie's talk with the harness's authority and isolation controls.
- [Safety and verification roadmap](harness/verification-roadmap.md) gives the
  recommended order and pass criteria for both tracks.
- [Voice runtime](architecture.md) describes the call workflow, Monitor
  contract, audio adapters, and delivery tracking.
- [Codex runtime](codex-runtime.md) describes session ownership, restart
  behavior, and the local and remote service boundaries.
- [Decision records](adr/README.md) explain the architecture choices.
