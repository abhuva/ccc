---
title: Codex runtime
description: Process ownership, transport, and restart behavior for Codex sessions in Monitor.
kind: reference
scope: codex
status: current
reviewed: 2026-12-15
---

# Codex runtime

The Codex service owns coding sessions on the selected machine. It uses the
Codex CLI profile of the Windows account running the service. Monitor presents
the session, relays operator commands, and starts the local service on demand.
The voice host owns its own calls, model jobs, and sessions. [Operator setup](operations.md#codex-sessions)

```mermaid
flowchart LR
    P["Codex panel in Trellis"] <-->|"Authenticated loopback"| M["Monitor adapter"]
    M <-->|"Local loopback"| L["Local Codex service"]
    M <-->|"Private Tailscale Serve HTTPS"| R["Office PC Codex service"]
    L <-->|"App Server JSONL over stdio"| LC["Local Codex CLI"]
    R <-->|"App Server JSONL over stdio"| RC["Office PC Codex CLI"]
```

| Component | Responsibility |
|---|---|
| `workspace_web/codex_panel.js` | Create or attach to a session, display activity, and send prompts, replies, answers, approvals and Stop. |
| `workspace_web/codex_manager.js`, `codex_management.py` | Present saved sessions and checkout inventory, and coordinate confirmed local maintenance. |
| `codex_bridge.py`, `codex_startup.py` | Relay authenticated workspace requests to the configured endpoint and share one bounded local startup attempt among panels. |
| `codex_service.py`, `codex_sessions.py` | Authorize the selected scope and directory, admit one active turn per session, persist receipts and bind replies, answers, approvals and Stop to live requests. |
| `codex_rpc.py`, `codex_activity.py` | Discover the native CLI, supervise its stdio transport, and turn protocol events into a bounded view of the conversation. |

## Connection and access

- Monitor checks the local listener when a local panel opens. If no service is
  listening, it runs `scripts/start-codex.ps1`. A successful startup detaches
  the service from Monitor. An occupied port is probed before any launch.
- The service binds the local API to `127.0.0.1:18773`. Starting with
  `-Remote` adds a separate listener at `127.0.0.1:18774` for private
  Tailscale Serve. Remote requests are relayed to an explicitly configured
  HTTPS Tailnet endpoint. Each listener uses a distinct bearer key and
  accesses its own sessions.
- The local client can select an existing absolute directory. Remote clients
  select a name from the execution host's configured project roots. Remote
  **Full access** also requires `allow_full` on that host. **Restricted** uses
  the Codex workspace-write sandbox and requests operator approval when needed.
  Directory, Git branch, filesystem changes, and CLI identity belong to the
  selected machine.

The versioned API exposes `GET /v1/catalog`, `GET /v1/usage`, `GET /v1/sessions`, and
`PUT /v1/sessions`. A session exposes `GET /v1/sessions/{id}/events` and
`PUT` operations `send`, `send-media`, `steer`, `answer`, `stop`, and `approve` under that same session path.
The event stream is newline-delimited JSON. The first frame supplies current
state and recent turns, and later frames update the transcript and approvals.
Reconnecting opens a fresh stream with current state.

When the stream advertises `canSteer`, Monitor can send text with the displayed
`activeRequest` and a fresh reply ID. The service claims each ID once during
that turn and binds `turn/steer` to the corresponding Codex `expectedTurnId`.
The service never replays input after interruption. Interactive sessions also
expose non-secret `item/tool/requestUserInput` questions in the pending
requests list. The `answer` route maps ordered responses to the original
question IDs. Approval decisions use the separate `approve` route. Resolution,
turn termination and disconnect clear pending requests.

The local listener exposes `GET /v1/manager` and per-session routes under
`/v1/manager/{id}/` for worktree inspection, settings, removal, and deletion.
Local favorites and lifecycle flags are persisted with the session. The
service persists a removal claim before asking Git to remove the worktree.
If Git removed both the folder and its registration before an interruption,
a subsequent explicit removal can finalize the saved state. After removal,
history loads from the Codex profile using `thread/turns/list`; turn admission
requires an available checkout.
The panel retains unchanged turns and skips DOM updates when a reconnect
returns the current transcript and status. Ready dots and Working lines
update their own tabs.

Send can include model, reasoning effort, and access settings. The service
validates them before claiming the turn and saves them with the submission.
Model and effort are passed to App Server for the turn. Changing access
resumes the same thread under the selected sandbox and approval policy.
The media route carries inline image bytes alongside optional prompt text
to the selected machine. The service validates them before admission and
passes them as Codex image inputs. Monitor event frames carry an attachment
count. The service persists the submission receipt, and Codex manages its
own transcript.
The usage route reads the signed-in account's Codex rate-limit windows on the
execution host and shares a short-lived cache across that host's panels.
The response carries window lengths, remaining percentages, and reset times.

Agent Skills uses `GET /v1/skills` for available checkout targets and
`PUT /v1/skills` for discovery or a selected definition. The service runs
App Server's `skills/list` for the target working directory without opening
a Codex thread. List results carry skill metadata. A detail request resolves
the skill ID from current discovery and reads that skill's `SKILL.md`. The
remote listener serves repository skills confined to a configured checkout or
an authorized session worktree. The pane presents the document as read-only
Markdown and displays its YAML frontmatter as text.

Monitor reads `GET /v1/processes` through the authenticated local listener
to label live App Servers in **Processes**. It reports PID, session name,
checkout label, and turn state for existing local sessions. Monitor samples
CPU, RAM, and VRAM on the execution machine. [Processes](operations.md#processes)

## Persistence and lifecycle

A panel holds a reference to its service and session. Saving a Monitor
workspace saves those references. Closing a panel or window detaches its
connection. The service retains the turn, pending questions and approvals.
The service gives each started or resumed session its own App Server
subprocess. Several sessions can run in parallel, and sessions using the
same directory share its working tree.

For an [isolated task](operations.md#codex-tasks-in-isolated-worktrees), the
same service records an explicit commit from the selected repository, creates
a dedicated branch and worktree, and uses that directory as the App Server
working directory. The original source stays authorized for the lifetime
of the task. A live event stream can reconnect to the same managed checkout
after a branch switch or detached HEAD. It reads the active turn from memory
and opens idle history read-only from the Codex profile if needed. This
doesn't resume the thread or change the saved task branch. The service
verifies the assigned branch for thread resumes, submissions, and approval
decisions. A retry of pending setup uses the same session ID and base commit.

The service writes thread references, settings, and submission receipts in
`var/codex-sessions/` on the execution host. Codex stores the full transcript
in its CLI profile. Monitor displays full messages for up to eight recent
turns. Activity details, including tool output and CLI reasoning summaries,
remain bounded.

After service restart, the session loads available history and reports a
turn interrupted by shutdown. The operator checks the outcome before sending
again. The service records prompt request IDs before dispatch and uses them
to recognize duplicate submissions.

| Local file or directory | Contents |
|---|---|
| `var/codex-sessions/` | Session settings, Codex thread references, and request receipts on the execution host |
| `var/codex-worktrees/` | Local checkouts for isolated tasks, retained for review across restarts |
| `var/codex-service.key` | Local listener key |
| `var/codex-service.json`, `var/codex-remote.key` | Project allowlist, remote access mode, and key on the execution host |
| `var/codex-peers.json` | Configured remote endpoints and keys on the Monitor machine |
| `var/codex-startup.log` | Output of the local service launcher when started by Monitor |

On POSIX, the service refuses keys with permissions broader than `0600`.
Restrict an exposed key to its owner and rotate it before restarting. Update
any clients configured with the previous key.

## Verification

### Offline fixtures

Run the [Windows offline suite](operations.md#offline-verification-on-windows)
or select `test_codex.py` with the Monitor runtime, `-RequireBrowser` and
`-ShardCount 3` for shards 1 through 3. A synthetic App Server exercises
startup, concurrent sessions, remote scope, approval and question handling,
replies, duplicate rejection, Stop and recovery. WebEngine fixtures drive
the composer, folder picker, transcript and panel reconnects. They check
the last paragraph of a long reply before and after reload. The service
fixture compares the complete reply across a restart. Disposable
repositories cover independent staging, cleanup safeguards and history.

Remote fixtures reconnect after a branch switch and detached HEAD. They
check the transcript, pending approval, and Stop through the terminal event,
then verify completed history opens read-only after a service restart.
For visible acceptance, switch branches in a disposable task during a turn,
close its panel, and reopen it from **Session Manager** on the same host.
Check that activity remains visible through a stream refresh and that
**Stop** reports the interruption. Reopen the idle session and verify its
transcript is visible and Send is disabled. Restore the task branch before resuming.

### Installed acceptance

1. Open **Browse folders…** in a local panel and choose a disposable project.
   Reopen the picker and cancel. Check that the selected path stays in the form.
2. Send a clarification with **Reply** during a running turn. Check that
   Codex follows it in the same turn. When Codex asks a structured question,
   reopen the panel before answering. Verify **Submit answers** continues
   the turn and any separate approval remains pending.
3. Edit the same committed file in two isolated tasks. Reopen each from
   **Session Manager**, check its branch, path and base in **Worktree**,
   and open the checkout in Explorer. Stage each edit independently and
   check that the source checkout is unchanged.
4. Open **Agent Skills**, inspect a definition, select a disposable worktree
   and refresh. Preview and confirm removal of a clean, integrated test
   worktree. Check that its folder disappears and history still opens.
5. For [Office PC](operations.md#run-codex-on-office-pc), use the read-only
   prompt procedure. Check the signed-in account’s allowance and repeat
   the reply and reconnect checks on that service.

### Enclave pilot

Run the pilot as a non-root user in a disposable WSL2 Linux distribution
with Python 3.11 or newer, Git, Docker with Buildx, and an Enclave build
that supports read-only worktree metadata. In that environment, run
`python3 scripts/check-codex-enclave.py` from the CCC checkout.
The first execution may build Enclave's Codex image. [Enclave installation](https://enclave.eclipse.dev/docs/getting-started/)

The script creates a synthetic repository, two linked worktrees, and a
separate loopback service. It starts a sandbox for one worktree, verifies
the permitted mounts and DNS policy, and initializes a signed-out Codex
App Server. A synthetic App Server drives the Monitor service contract
through reconnect, Stop, approval, and restart without sending prompts to
a provider. The script stops its own sandbox and removes its temporary
files. [Pilot decision](adr/043-pilot-enclave-codex.md)

To include the embedded Windows panel in the pilot, provide the WSL path to
the Python interpreter from `var/monitor-runtime` with `--windows-python`.
This check uses a temporary Monitor instance and the pilot service's
loopback port, so it can recreate the panel while an approval is pending
and send Stop through the same controls used by the desktop.
