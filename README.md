# Chaos Control Center

Chaos Control Center (CCC) is a personal computing environment built around
a standalone harness, headless modules, workflow orchestration and
replaceable frontends.

CCC combines capabilities into workflows and runs eligible work locally or
on approved machines across a private network. Placement depends on
available resources, permissions and the needs of each workflow.

Development follows the gradual migration of everyday work, with an
emphasis on interoperability, efficient use of hardware, local control
and portable data. Windows is the primary development platform today.
Linux is the intended future primary platform.

## Open CCC Monitor on Windows

Double-click **Start CCC.bat**. Install `uv` on PATH for first-run setup.
**Start Monitor.bat** and **Start Voice Harness.bat** still work. You can
also run `.\scripts\start.ps1 -Monitor`. [Setup and troubleshooting](docs/operations.md#monitor)

With the voice host stopped, use **Open Navigation** to browse
[files](docs/operations.md#file-explorer), explore a
[committed code graph](docs/operations.md#code-graph), or open a
[Codex session](docs/operations.md#codex-sessions) with its own service.
Save a [workspace](docs/operations.md#named-workspaces) to keep related panels together.

For chat and calls, install the [speech bundle](docs/operations.md#windows-bundle)
under `var` or the sibling `kindroid/var`. Pass `-Assets` to `scripts/start.ps1`
for another location. Click **Stopped** to start the host, select a session
in **Chat → Profile**, then open **Chat → Kindroid Hannah**.
[Phone access](docs/operations.md#phone-calls) and [worker routing](docs/operations.md#model-routing)
require separate setup.

## Retroid Pocket 6

See the [Armada setup and upgrade guide](docs/armada.md) for the native Linux
host, handheld Monitor, private phone gateway and hardware checks.

## Documentation

Start with the [workflow index](docs/README.md), [vision](docs/vision.md)
and [design principles](docs/principles.md). The [published guide](https://abhuva.github.io/ccc/)
covers setup, daily workflows and troubleshooting.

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

## Licensing and repository policy

See the [license map](LICENSE) and [third-party inventory](THIRD_PARTY.md).
Original software and documentation have separate terms under
[MPL 2.0](LICENSES/MPL-2.0.txt) and [CC BY-SA 4.0](LICENSES/CC-BY-SA-4.0.txt).
The bundled Trellis workspace has additional restrictions. Distribution
of the combined frontend remains under review.

I maintain CCC for my own hardware and workflows. You are welcome to
clone, fork, modify and use it under the applicable licenses. I do not
accept issues, pull requests or feature requests. I offer no support,
compatibility guarantees or release schedule.
