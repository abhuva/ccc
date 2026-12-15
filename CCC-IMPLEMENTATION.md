# Chaos Control Center implementation plan

**Historical handoff.** The implementation and device integrations have moved
to `main`. For current instructions use [deployment](docs/deployment.md)
and the [implementation review](docs/harness/review.md). The branch names
and checklists below describe the original handoff.

**Office PC handoff · 15 December 2026 · branch `ccc/implementation-plan` · base `ce16314`**

## Start here

> Implement Stage 1 of this plan on the Office PC. Read AGENTS.md and ADR-082.
> Work through the checkboxes, verify the result and leave reviewable commits
> on the working branch. Keep installed services and data working. Record
> any remaining operator actions. Stop before repository administration,
> rollout or Stage 2 unless Marc explicitly includes them in the new session.

The current branch contains the plan and the [accepted scope decision](docs/adr/082-personal-computing-environment.md).
It does not contain the laptop's unrelated, uncommitted Codex display changes.
Do not remove concurrent work, reconstruct those edits or change the service
hosting this session. The base already includes the refreshed runtime guides
and Codex questions during active turns. The old root review and remediation
files were retired. Use the [current review](docs/harness/review.md).

**Success by morning** means a checkout that introduces CCC consistently,
still starts the existing applications, preserves all installed identities,
and includes tested changes and a clear cutover checklist. Keep the work
single-operator and incremental. Finish independent tasks if a dependency,
permission or legal question blocks one item.

### Get the right checkout

Start with `git status --short`. If already on this branch, check its tip
against the remote. From an existing Office PC clone, these commands prepare
a separate directory without switching the installed checkout. Run them
before opening the implementation session if practical.

```powershell
git fetch origin ccc/implementation-plan
git worktree add --no-track -b ccc/office-implementation ..\ccc-office origin/ccc/implementation-plan
Set-Location -LiteralPath ..\ccc-office
git status --short --branch
git log -1 --oneline
```

If the branch or directory already exists, inspect `git worktree list`
and resume the correct worktree. A new clone can instead use
`git clone --branch ccc/implementation-plan https://github.com/abhuva/voice-harness.git ccc-office`
before the rename. Keep an existing session's assigned worktree if it
already descends from the plan. Never reset a dirty checkout or switch
a live worker's code underneath it. When using a remote Codex panel, select
an approved Office PC project and confirm its checkout and branch before
editing. A new folder is not automatically an enrolled remote project.
Keep existing project grants and access settings intact.

Read [README](README.md), [documentation map](docs/README.md),
[AGENTS](AGENTS.md), ADR-082 and its related decisions, then the
[design](docs/harness/README.md), review, relevant source and tests.
Use the [operator guide](docs/operations.md) and
[verification roadmap](docs/harness/verification-roadmap.md).
Check the actual branch before relying on any paths below.

## Decisions to preserve

- Use **Chaos Control Center**, abbreviated **CCC**, and lowercase **ccc**
  for the GitHub slug. Keep **Monitor** as the current desktop workspace.
  Retain established names for features, providers, agents and people.
- Today CCC is a general-purpose personal harness. Its longer-term role is
  Marc's main workspace across machines. A personalized, minimal Linux
  environment or OS is a possible destination. No kernel, distribution,
  shell replacement or platform rewrite belongs in this milestone.
- Build by migrating real workflows. Conversations and local model work
  have largely moved over. The next important examples are project
  management, proposal and funding writing, and administration of multiple
  organizations. Use invented examples. Avoid publishing personal records
  or claiming complete compatibility with previous tools.
- Keep knowledge in portable Markdown, YAML frontmatter and other documented
  text formats where practical. Preserve links, relative paths, unknown
  fields and user formatting on edits. Distinguish authoritative files from
  derived indexes, previews and caches. Keep transactional records for
  claims, receipts, approvals and recovery. Document backup, export and
  rebuild boundaries. No bulk conversion of existing databases or vaults.
- Windows is primary now. Linux is the future primary target. Define
  portability by equivalent outcomes for each supported capability.
  A small ARM node, handheld and graphics workstation may offer different
  capabilities. Avoid promises of tested Linux desktop or device support.
- Measure idle, cold, warm and active costs separately. Prefer optional
  dependencies, on-demand loading, safe release of unused resources and
  small installations. Preserve interactive priority, voice reservations,
  conservative handling of uncertainty and explicit cloud grants.
- One maintainer, personal use, public cloning and forking subject to
  applicable licenses. No issues, PRs, support commitment, release schedule
  or obligation to achieve general feature parity.

## Stage 1 — Office PC implementation

### 1. Inventory and protect compatibility

- [x] Run the following against tracked files. Classify each group as
  presentation, live documentation, historical evidence, compatibility
  identity, generated content or third-party material. Keep a short record
  of exceptions in the handoff. Repeat the search when finished.

```powershell
git grep -n -i -E 'voice[ _-]?harness|abhuva\.github\.io|github\.com/abhuva/' -- ':!**/vendor/*' ':!uv.lock'
git ls-files | Select-String 'AGENTS|SKILL|README|\.github/|\.bat$|\.toml$|LICENSE|NOTICE'
```

- [x] Keep `voice_harness`, the `voice-harness` distribution, current CLI
  entry points, `uv.lock` identities, environment variable names, service
  addresses, storage paths, keys, Android application IDs and installed
  project roots stable. Check `monitor_ipc.py`, `codex_bridge.py`,
  `codex_service.py`, `node_protocol.py`, `review_contract.py`,
  `local_file_updates.py`, `phone_web/listen.js` and `workspace_kin_tell.py`.
  Preserve header names, proof inputs, MIME types, lock namespaces,
  browser receiver IDs and existing Office PC SSH paths.
- [x] Identify Qt application or organization names used for persisted
  settings separately from window titles. Check process detection and
  titles used by clients. Never perform a global rename.

### 2. Establish identity and development guidance

- [x] Rewrite the existing `README.md`. Keep one canonical README. Use this
  opening as the editorial baseline, with no paragraph about project origins.

> # Chaos Control Center
>
> Chaos Control Center (CCC) is a personal computing environment built around
> a standalone harness, headless modules, workflow orchestration and
> replaceable frontends.
>
> CCC combines capabilities into workflows and runs eligible work locally or
> on approved machines across a private network. Placement depends on
> available resources, permissions and the needs of each workflow.
>
> Development follows the gradual migration of everyday work, with an
> emphasis on interoperability, efficient use of hardware, local control
> and portable data. Windows is the primary development platform today.
> Linux is the intended future primary platform.

- [x] Follow with Monitor startup, useful workflows with the voice host
  stopped, optional speech setup, documentation, development, licensing and
  repository policy. Preserve working setup commands. Suggested policy text
  follows.

> I maintain CCC for my own hardware and workflows. You are welcome to
> clone, fork, modify and use it under the applicable licenses. I do not
> accept issues, pull requests or feature requests. I offer no support,
> compatibility guarantees or release schedule.

- [x] Create `docs/vision.md` for current workflows, the cross-device
  workspace and the long-term Linux direction. Create `docs/principles.md`
  for boundaries, resource costs, portability, data longevity and decision
  criteria. Link both from the README, docs map, design and agent guide.
- [x] Rewrite `AGENTS.md` so every workflow follows ADR-082. Keep the
  concrete voice, provider, authority, history, delivery, private-data,
  accessible status, cancellation, test isolation and CodeRabbit rules.
  Explicitly separate future direction from current implementation scope.
  Review `.agents/skills/verify-codex-session/SKILL.md`, tracked development
  prompts, CI and script guidance. Retain the session verification procedure.
  Do not change agent permissions, enabled tools or runtime prompts for branding.
- [x] Update `docs/README.md`, `docs/operations.md`, `docs/harness/README.md`,
  `docs/harness/diagrams.md` and `docs/harness/review.md`. Show the five
  responsibilities in ADR-082, a local workflow and a remote example.
  Show who owns data, cancellation and reconnection. Keep specialized
  voice and Codex guides, existing anchors and historical ADRs intact.
  Keep `stack.md` a proposal. Mark current behavior, target and outstanding
  verification separately.
- [x] Update `zensical.toml` title, description, navigation, repository and
  Pages links. Use the target URLs in the candidate branch and coordinate
  publication with the rename. Review frontmatter and all external references.
  Keep generated `site/` out of Git. Verify ADR-082 remains indexed once.

### 3. Apply visible branding

- [x] Change the description in `pyproject.toml` and review package
  metadata. Add `Start CCC.bat` as the preferred desktop entry point.
  Preserve `Start Monitor.bat` and `Start Voice Harness.bat` as working
  entry points using the same launch path. Avoid duplicate startup,
  changed flags, swallowed failures or a new speech dependency.
- [x] Use **CCC Monitor** for product-qualified workspace titles and
  **Chaos Control Center** for the product. Review `scripts/start.ps1`,
  `__main__.py`, `workspace_app.py`, `workspace_window.py`, `window.py`,
  `monitor_app.py`, `workspace_web/index.html`, process panels, phone
  HTML, CLI help, error text and accessibility labels under
  `src/voice_harness/`. Keep the workspace uncluttered and retain the
  actual feature names used in navigation.
- [x] Audit `integrations/`, `android/` and scripts for operator-visible
  wording versus machine-parsed strings. Update source templates alongside
  generated labels when applicable. Preserve provider behavior, command
  syntax, status interpretation, protocol compatibility and attribution.
  Do not redeploy an integration or change an installed client.

### 4. License original work and identify exceptions

- [x] Inventory provenance and distribution boundaries before applying
  license metadata. Check source, docs, embedded examples, generated files,
  bundled assets, optional downloads and dependencies. Separate code Marc
  can license from material governed by others.
- [x] Preferred split for original work is [MPL 2.0](https://www.mozilla.org/en-US/MPL/2.0/)
  for software and [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)
  for documentation. Marc's personal use does not add a commercial-use ban
  to these terms. Explain file-level sharing for covered code and attribution
  and share-alike for adapted documentation. See the [Mozilla FAQ](https://www.mozilla.org/en-US/MPL/2.0/FAQ/)
  and [Creative Commons software guidance](https://creativecommons.org/faq/).
- [x] Provide a root license map, official unabridged texts under
  `LICENSES/`, appropriate notices for covered source and a third-party
  inventory. Link these from the README and docs. Check the contents of
  built packages, including license files and notices. Avoid claiming a
  single license for the combined application.
- [x] Preserve the bundled Trellis terms including local modifications in
  `src/voice_harness/workspace_web/vendor/`, plus Lucide and MapLibre notices.
  Review [PyQt licensing](https://www.riverbankcomputing.com/software/pyqt/intro),
  WebEngine and distribution of the frontend together with Trellis.
  Separate notices alone cannot establish compatibility. If unresolved,
  document exactly which files or combination need a decision, leave
  disputed grants and metadata pending, and finish the other changes.
  Do not publish binaries, acquire commercial rights or silently relicense
  vendor files.

### 5. Verify the candidate

Use synthetic data and the repository's [Windows verification procedure](docs/operations.md#offline-verification-on-windows).
Never inspect or copy a credential file. Do not start a live Kindroid
test, send messages, operate real sessions, use private documents, make
model downloads or restart Office PC services for these checks.

| Area | Regression coverage and expected result |
|---|---|
| Launch | Extend `tests/test_monitor_launcher.py` with a disposable path containing spaces, new and legacy batch entry points, one launch, existing flags and setup failure reporting. Monitor still opens without speech assets. |
| Frontend | Update `test_window.py` and `test_workspace.py` to check titles, accessible labels and paths. Keep the existing masthead constraint, layout restoration, keyboard navigation and filename handling. |
| Sessions | Run Monitor, Codex, phone and saved-session fixtures. Reopen the same synthetic session with history, approval and pending state intact. No duplicate start, submission or replay. |
| Workers | Verify existing IPC, signed requests, node discovery, routing, cancellation and claims with `test_harness_contract.py`, `test_node_placement.py`, `test_review.py` and `test_process_monitor.py`. |
| Documents | Run Bases and workspace editor tests. Use a disposable Markdown/YAML example with unknown keys, Unicode and relative links. Verify a read or reindex leaves source files unchanged. |
| Integrations | Run affected Hannah and phone fixtures, including Node tests invoked by Python. For Android changes run the affected Gradle build and fixture on disposable tooling per `.github/workflows/contracts.yml`. Keep application IDs unchanged. |
| Docs and packaging | Check Markdown links, fragments, nav, Mermaid rendering, target URLs, both license links, launcher paths and current vs future wording. Verify locked dependency resolution and wheel entry points, assets and notices. |

**Windows commands.** Run inside a clean implementation worktree. Prefer
existing complete test runtimes. For a fresh isolated environment the
following follows the CI dependency setup. Use the existing approved
dependency sources. Do not sync over an installed service environment.

```powershell
uv sync --locked --extra monitor
uv pip install --only-binary :all: -r requirements-phone.txt
node --version
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
$test = @{ Assets = '.'; Python = $python; TimeoutSeconds = 60 }
foreach ($suite in 'test_monitor_launcher.py','test_window.py','test_monitor.py','test_phone.py') {
    .\scripts\test.ps1 @test -Pattern $suite
}
foreach ($i in 1..5) {
    .\scripts\test.ps1 @test -Pattern test_workspace.py -RequireBrowser -ShardCount 5 -Shard $i
}
foreach ($i in 1..3) {
    .\scripts\test.ps1 @test -Pattern test_codex.py -RequireBrowser -ShardCount 3 -Shard $i
}
```

Run additional affected modules the same way, then the full suite.
The wrapper runs modules and shards as isolated children. Keep redirected
output and the 60-second maximum for each child. Inspect the captured
failure before any rerun. No signal zero, console events or process-tree
termination. Separate skips and missing prerequisites from passes.

```powershell
.\scripts\test-all.ps1 -Assets . -Python $python -MonitorPython $python
uv lock --check
uv build --wheel --out-dir .\var\ccc-wheel
py -3.13 -m venv var/docs-venv
.\var\docs-venv\Scripts\python.exe -m pip install -r requirements-docs.txt
.\var\docs-venv\Scripts\zensical.exe build --clean
Test-Path .\site\index.html
git diff --check
git status --short
```

Check each exit code. Inspect the generated site, including the project
subpath `/ccc/`. Run the headless contract selection on Linux where available
using the existing CI matrix. Report unavailable environments honestly.
A push to this branch alone does not run the main-branch workflows.

**Live acceptance is separate.** After operator coordination, check the
installed Windows shortcut, old launcher, workspace layout, session history,
phone identity, worker inventory and a harmless synthetic remote job. Confirm
Monitor reconnects without starting a second host. Check the intended
service version on each machine. Restarting a frontend leaves independent
services running. Schedule updates around active work. A live Kindroid test
requires Marc's explicit approval, advance disclosure of reads and mutations,
and a disposable conversation.

### 6. Finish the overnight branch

- [x] Keep commits small, grouped by documentation, branding and tests,
  licensing, and rollout guidance. Review staged paths and diffs. Keep
  keys, private files, models, builds, caches and test logs out of Git.
- [x] Record the branch, base and final hashes, changed surfaces, retained
  identifiers, license exceptions, commands, results, skips and remaining
  operator checks in the session summary. Update the checklist with actual
  outcomes. Leave a clean worktree for review.
- [x] If instructed to publish the implementation branch, push its own
  name and verify the remote hash. No force push, PR, merge to main,
  repository administration or deployment is implied by the plan push.
  Keep the original plan branch available if using a separate worktree.

## Stage 1 results · 15 December 2026

Branch `ccc/implementation-plan` started from the published plan
`d689e73a5ff47089c8d1ea75518e712a3ad6a600` (project base `ce16314`).
Documentation and guidance are in `96d7ec5`, launchers, clients and fixtures
in `27e86c1`, and the license map and packaging in `5bdaa77`. The handoff
commit completes the candidate. Compare `git rev-parse HEAD` with
`git ls-remote origin refs/heads/ccc/implementation-plan` for the published tip.

### Inventory and exceptions

Repeated the tracked-file searches in section 1. Presentation changes cover
Monitor, the classic desktop, CLI messages, processes, browser phone,
Android phone service errors and Hannah integration labels and templates.
The live guides and Zensical configuration use the target identity.
Historical decisions retain their original wording. The project site and
repository links target cutover. Generated site, builds and logs stay local.

- Kept the distribution, imports, entry points, lockfile, subprocess patterns,
  environment variables, service addresses, proof bytes, headers, review
  media type, IPC and document lock names. The launcher paths retain their
  original Monitor switch or default dispatch. Qt display names and titles
  changed. No settings organization or application key changed.
- Kept session receipt origins on the wire and translated the system badge
  in both clients. Preserved storage, browser receiver keys, Android IDs,
  Office roots, SSH location, registered project and scheduled task examples.
  No runtime prompt, authority, CI trigger or installed service change.
- See [LICENSE](LICENSE) and [THIRD_PARTY.md](THIRD_PARTY.md). Preserved
  the official [MPL text](https://www.mozilla.org/media/MPL/2.0/index.815ca599c9df.txt)
  and [CC text](https://creativecommons.org/licenses/by-sa/4.0/legalcode.txt)
  byte for byte. Vendor files and notices remain unchanged. The combined
  Trellis, PyQt and WebEngine distribution decision and package-wide license
  declaration remain open. No binary publication.

### Synthetic verification

Used the commands in section 5 with a fresh Windows environment, CPython
3.14.9 and Node 24.14.1. Locked Monitor sync and binary phone dependencies
succeeded. Added `tzdata` only to the test environment after the daylight
saving case skipped. Reran Bases successfully. Fixed launcher fixture
decoding of the localized Windows pause prompt and checked the rerun log.

| Check | Result |
|---|---|
| Targeted `scripts/test.ps1` | All 22 groups succeeded. Launcher, window, Monitor, phone, sessions, harness contract, node placement, review, process monitor, Bases, four Hannah modules including Node, five workspace and three Codex browser shards. Rechecked changed receipt and accessibility cases. Two Codex platform skips. |
| `scripts/test-all.ps1` | Exit 0 across 40 modules in 46 groups. 535 cases, 524 passed, 11 skipped, zero failures. Eight opt-in installed-model checks including OCR, two symlink tests without Windows privileges and one POSIX permissions case skipped. |
| Behavior | Disposable checkout with spaces, single invocation and failure status, embedded workspace without speech assets, layout and navigation, reconnect and pending approvals, isolated edits to the same file, duplicate suppression, cancellation and routing passed. Two scans and queries preserved the Markdown and Bases files byte for byte, including Unicode, a custom YAML field and a relative link. |
| `python -m voice_harness.code_graph --check HEAD` | At `5bdaa77`, 231 files, zero findings, no incomplete core. |
| `uv lock --check` and `uv build --wheel --out-dir var/ccc-wheel` | Passed. Build backend minimum raised for standard license file metadata. Checked three entry points, all 318 tracked source and asset files including vendor notices, four license documents and absence of an aggregate license claim. |
| `zensical build --clean` | Used `uv venv --python 3.13 var/docs-venv` and `uv pip install --python var/docs-venv/Scripts/python.exe -r requirements-docs.txt`. Verified index, all 97 pages, internal links, fragments, canonical paths, navigation including ADR-082 once, repository paths and license links. Six diagrams rendered in headless Edge with local pages served under `/ccc/`. Live GitHub metadata requests were blocked during the preview. |
| Repository | Reviewed staged paths and ran `git diff --check` across the candidate. No installed state, secrets, generated packages or test logs included. |

### Outstanding verification

- Android changed one error string. The Gradle wrapper stopped before
  compilation because Java is unavailable. No Android SDK or disposable
  emulator was available. Run the JDK 17 builds and alarm fixture in
  `.github/workflows/contracts.yml` on a provisioned runner. Linux contract
  checks also remain pending because this Windows machine lacks WSL and
  a Linux container runtime. A branch push does not run the main workflows.
- Follow the live acceptance in section 5 after coordination. Check the
  installed shortcuts, layouts, same-session recovery, phone identity,
  worker inventory, versions and reconnect without duplicate starts.
  No live provider, private data, device, model or Office service exercise.
  Verify live Pages and repository links during cutover. No rename,
  administration, deployment or Stage 2 migration was performed.

## Coordinated GitHub cutover

Perform this separately when the candidate is accepted and Marc authorizes
the external changes. The planning push leaves the current repository and
settings in place.

1. Check owner access and availability of `abhuva/ccc`. Record the current
   default branch, main SHA, Pages source, About text, settings and open
   work. Check branch rules for PR requirements. Preserve work and access.
2. Coordinate merging the candidate and [renaming the existing repository](https://docs.github.com/en/repositories/creating-and-managing-repositories/renaming-a-repository)
   from `abhuva/voice-harness` to `abhuva/ccc`. Preserve history, visibility,
   forks and default branch. Avoid reusing the old name. Set the website to
   `https://abhuva.github.io/ccc/`. Suggested About text follows.

   > Chaos Control Center is a personal harness for headless modules,
   > workflow orchestration and distributed execution across private hardware.

3. Suggested topics are `personal-computing`, `workflow-orchestration`,
   `local-first` and `distributed-computing`. Disable
   [Issues](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/disabling-issues)
   and [Pull requests](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/disabling-pull-requests).
   Verify direct maintenance and CI still work. Keep push and manual
   verification available. Review PR-only checks before retiring any trigger.
4. Update each clone's origin preserving SSH or HTTPS. Check separate push
   URLs, linked worktrees, automation, bookmarks and Office project
   registrations. Keep physical checkout names unchanged. Verify fetch
   and compare the remote main SHA from both machines.
5. Check Pages settings and the main-branch documentation run. Trigger the
   main workflow if necessary. Verify the new site root, deep links, search,
   assets, diagrams and source links. GitHub excludes project site URLs
   from repository redirects. Record stale external links explicitly.
6. If verification fails, pause rollout. Keep existing installations on the
   known working revision. Revert affected commits on a review branch or
   restore documented settings with operator approval. Do not rewrite
   history, recreate the repo, delete the old checkout or reset user data.

## Stage 2 — Internal identifiers and installed migration

Plan separate changes only where they provide measurable benefit. Permanent
compatibility names are acceptable. A GitHub rename alone requires no
namespace, database or on-disk relocation.

| Order | Work | Evidence before retiring old behavior |
|---|---|---|
| 1 | Map consumers, launcher paths, service roots, locks, schemas, device IDs and registered projects. Replace the fixed Office path in `workspace_kin_tell.py` with validated deployment configuration and a compatible fallback. | Test original, renamed and space-containing paths, missing config and unapproved roots. No host paths supplied by provider text. |
| 2 | Evaluate package name availability, imports, entry points and CLI aliases. Update packaging, lockfile, subprocess launchers, scripts, installers and CI together if changing them. | A clean wheel install and an upgrade both start the same services. Old commands and imports work throughout the transition. |
| 3 | Version any necessary IPC, authentication and worker protocol changes. Define old/new compatibility, explicit rejection and upgrade order. Maintain one claim and lock domain. | Old/new client and worker combinations preserve grants, receipts, pending work, cooldowns and duplicate suppression. Unknown versions fail clearly. |
| 4 | Design opt-in, reversible state moves only when necessary. Cover session references, layouts, local storage, Android identity, settings, indexes, history and unresolved deliveries. | Synthetic backup, interrupted migration, retry and restore preserve IDs and records without replay. Existing device and app data survive. |
| 5 | Coordinate one idle machine at a time, retaining rollback versions and testing reconnects. | Operator verifies both machines, devices and recovery separately. Retire aliases only after documented acceptance. |

## Stage 3 — Incremental evolution

Choose the next change by the workflow it unlocks. Record consequential
decisions with new stable ADR numbers. Treat these as follow-up work.

| Current evidence | Next useful change | Acceptance |
|---|---|---|
| `scripts/start.ps1` still uses the speech runtime for headless startup. `__main__.py` wires tasks, Bases and Hermes into the voice application. | Separate core startup from optional speech dependencies. Prove one useful headless non-voice workflow first. | A clean host runs that workflow without speech assets or a GUI. Voice still passes its existing suite when enabled. |
| `harness.py` understands recognition startup and call phases. | Let workflows declare resource needs, priority, reservations and safe yield points. | Competing synthetic work preserves call responsiveness, conservative RAM/VRAM admission and cancellation. Measure cold and warm behavior. |
| Monitor, Codex, workspace jobs and workers have different lifetimes. | Keep state with the responsible service. Reuse contracts where the semantics match. | Close and reopen clients during work and approvals. Restore status after interruption. Reject stale results and duplicate effects. |
| OCR uses SSH, models use routed workers and Codex has a separate session API. | Move deployment assumptions into configuration. Select only permitted, capable nodes. Preserve distinct transports where useful. | Exercise local and remote fixtures, stale inventory, missing capacity, disconnects, unconfirmed stop and delayed results. No implicit retry of uncertain effects. |
| Windows adapters and speech assets dominate installation. | Isolate device and OS dependencies. Pilot a Linux headless capability before widening desktop or ARM coverage. | The same contract passes on Windows and Linux with measured idle and active cost. Record hardware-specific limitations. |
| Knowledge workflows are still moving over. | Start with a synthetic project folder, proposal, funding deadline and two organizations. Reuse editing, Bases and planning where useful. | Read and edit outside CCC, rebuild indexes, preserve relationships and restrict agent access to the selected scope. Require operator intent for external effects. |

A successful migration should leave the files useful even if CCC is replaced.
