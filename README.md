# Voice Harness

[Read the Voice Harness documentation](https://abhuva.github.io/voice-harness/)

A Windows harness for saved text and voice conversations, with a Trellis workspace
for operation and monitoring. The voice host and Codex session service run
independently of Monitor. Approved Tailnet workers can run speech recognition,
synthesis, JevOS scoring, and local text completion.

## Start on Windows

1. Open **Start Voice Harness.bat** or **Start Monitor.bat**. When the Monitor
   runtime is missing, the launcher sets it up with `uv`.
   [Monitor setup](docs/operations.md#monitor)
2. To run the voice host, install the speech bundle under `var` or the sibling
   `kindroid/var`. Use `-Assets` on `scripts/start.ps1` to select another
   bundle. For voice and chat, click the red **Stopped** status in the top bar.
   The green **Connected** status opens the shutdown confirmation for a
   headless host. [Monitor controls](docs/operations.md#monitor)
3. Use **Chat → Profile** to open or create a conversation and **Chat → Kindroid Hannah**
   to send a message or start a call. Desktop text, desktop voice, and phone
   calls can continue the same session. [Sessions and profiles](docs/operations.md#reply-profiles) · [Android app](docs/operations.md#use-kindroid-hannah-on-android) · [Browser phone calls](docs/operations.md#browser-phone-calls)

## In Monitor

Use **Open Navigation** to find panels, including ones missing from a
custom sidebar. The [documentation map](docs/README.md) groups workflows by task.

- [Workspaces](docs/operations.md#named-workspaces) · [File Explorer](docs/operations.md#file-explorer) · [Bases](docs/operations.md#bases) · [OCR](docs/operations.md#ocr-a-pdf-or-image) · [Supernote](docs/operations.md#import-a-supernote-notebook)
- [Hannah tools and Kin Tell](docs/hannah-tools.md) · [Personal tasks](docs/operations.md#hannah-tasks) · [Phone alarms](docs/hannah-alarms.md)
- [Project planning](docs/operations.md#task-planning) · [Code Graph](docs/operations.md#code-graph) · [Codex](docs/operations.md#codex-sessions) · [Hermes](docs/operations.md#hermes-chat)
- [Voice settings](docs/operations.md#tts-and-voice-cloning) · [Text completion](docs/operations.md#text-completion) · [Model routing](docs/operations.md#model-routing) · [Diagnostics](docs/operations.md#nodes-and-activity)

## Develop

Read [AGENTS.md](AGENTS.md) and the [documentation map](docs/README.md).
Start with a targeted `.\scripts\test.ps1 -Pattern test_call.py` run, then use
`.\scripts\test-all.ps1 -Assets .\var` for the full [Windows offline suite](docs/operations.md#offline-verification-on-windows).

## Build the documentation

The Markdown under [docs/](docs/README.md) is the source for the Zensical site.
From PowerShell, create a documentation environment and build the site.

```powershell
py -3.13 -m venv var/docs-venv
.\var\docs-venv\Scripts\python.exe -m pip install -r requirements-docs.txt
.\var\docs-venv\Scripts\zensical.exe build --clean
```

Run `zensical serve` from that environment for a local preview at
`http://127.0.0.1:8767/`. The GitHub Actions workflow builds and deploys the
site on pushes to `main`.
