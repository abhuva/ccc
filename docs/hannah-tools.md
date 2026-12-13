---
title: Hannah tools and reports
description: Route Kindroid action requests through the voice host and optionally publish temporary observations.
kind: guide
scope: voice-harness
status: current
reviewed: 2026-12-13
---

# Hannah tools and reports

In **Kindroid Hannah**, a small **tool-call** pill on Hannah's message replaces
the raw `<kr_action>` block. Hover over the pill or focus it with Tab in Monitor
to inspect the full program name and input as plain JSON. Click to inspect on
the desktop or tap on a phone. Inspecting a request never runs it.

The host saves these details in the session, including titles and labels.
Treat session backups as private. Imported history can also show the pill.
Earlier replies saved without the original arguments cannot recover them.
Tool-only replies are silent. Speech and replay use just the conversation text.
**System** reports what the service actually did. A queued alarm still needs
the phone to apply it.

## Switch from a network App

1. From the repository root, build both intent-only Apps into a fresh folder.

    ```powershell
    py -3 integrations/kindroid/intents/build.py var/intent-apps
    ```

2. Use the existing Kindroid program IDs `hannah-tasks` and `hannah-alarms`.
   Follow the [App upload steps](operations.md#connect-from-kindroid-web)
   using **only** the generated `kin.json` and `main.js` in each program's
   Git repository. The generated manifests have no grants. Verify the proposed
   versions are active and attached only to Hannah's one-to-one chat. Check
   that no old App can still send the same request before enabling local routing.
   Enabling both routes risks duplicate writes. Turn off local routing before
   reverting an App.
3. Keep the existing task database and [phone alarm bridge](hannah-alarms.md).
   On the same host, use `local` for the Monitor database or point to a
   loopback App listener. For Office PC use private Tailscale Serve on separate
   HTTPS ports for each App listener. For example, after checking port availability
   and existing routes, map HTTPS 9444 to `http://127.0.0.1:8789` for tasks
   and 9445 to `http://127.0.0.1:8791` for alarms. Keep Monitor's operator
   listener and the phone listener separate. No public Funnel is needed.
   The existing publish script enables Funnel, so skip it for this route.
   Retire only the old App routes after checking for other users of each port.
4. For HTTP services set `HANNAH_TASKS_TOKEN` and/or `HANNAH_ALARMS_TOKEN`
   in the voice host's private `.env` to the corresponding App listener tokens.
   Keep the phone and operator credentials separate. Rotate tokens previously
   shared with the cloud App. Direct local tasks need no service credential.
5. Create `var/hannah-tools.json` in the running host checkout. Start with
   the smallest set of actions you want Hannah to invoke unattended.

    ```json
    {
      "kin": "KINDROID_AI_ID",
      "actions": ["hannah-tasks.add_task", "hannah-alarms.set_alarm"],
      "hannah-tasks": "https://office-pc.example.ts.net:9444",
      "hannah-alarms": "https://office-pc.example.ts.net:9445",
      "report_actions": []
    }
    ```

`kin` names the environment entry holding the approved Kin ID. Each tool
checks the current destination against it. Service origins must have an explicit
port, with HTTPS on a Tailnet host or HTTP on 127.0.0.1. The host appends the
fixed endpoint. `local` uses `var/hannah-tasks.sqlite3` and is refused when
Monitor has a remote task configuration. There is no offline fallback.

Other grants are `hannah-tasks.find_tasks`, `hannah-tasks.update_task`,
`hannah-alarms.list_alarms`, `hannah-alarms.edit_alarm` and
`hannah-alarms.delete_alarm`. Edits and deletions require exact IDs.
Remove the file to disable future dispatches. A call or an API key alone
grants no local actions.

Hannah can place one complete `<kr_action>` request anywhere in a successful
live reply, including between sentences on the same line. Surrounding text
and Markdown have no effect. Even a quoted example can run if it contains a
valid request for an enabled action. Enable only operations you trust this Kin
to request.

Malformed or multiple requests cannot run. A literal opening tag in Marc's
input also disables dispatch for that reply. Raw JSON, refreshed history and
replay cannot dispatch.
Keep the harness profile and conversation private.

If the service cannot confirm a write, check the task list or phone before
making another request. A persisted System receipt records the request ID
for ambiguous writes. The host never automatically repeats an interrupted
or uncertain effect. Stopping after dispatch cannot undo a write.

## Optional temporary reports

Use this only after unattended delivery and next-turn visibility are verified
for the intended account. Leaving it off keeps outcomes inside the harness.
The reporter runs separately and never posts a chat message as Marc.

1. With Python 3.11+ in PowerShell, from the checkout root, set
   `$env:PYTHONPATH = (Resolve-Path .\src).Path` in the reporting shell.
   Run `py -3 -m voice_harness.kindroid_reports --initialize` and enter the
   intended Kin ID. This creates a private `var/receiver.json` with a fresh
   signing key. Never commit, log or share it outside this dedicated receiver.
2. Install only the two files in `integrations/kindroid/hannah-reports`
   as a separate App. Allow its inbound webhook and attach only the intended
   Kin. With the CLI targeting that program, use
   `node <path-to-kin.mjs> files put receiver.json var/receiver.json` once.
   This file lives in the program's private storage. Coding keys with file
   access can read it. Restrict those keys. Replacing it resets replay protection.
3. Save the private inbound address and approved observation sources in
   `var/hannah-reports.json`. Treat the URL as a credential.

    ```json
    {
      "enabled": true,
      "webhook": "https://in.kinusercontent.com/REPLACE_WITH_PRIVATE_PATH",
      "sources": ["hannah-tasks.add_task"]
    }
    ```

4. For tool receipts, include the same full action name in `actions` and
   `report_actions` in the tools file. This opts future results into temporary
   sharing with that Kin, including titles, labels and IDs. Up to 20 lines
   per receipt are retained for 30 minutes. To revoke publication, remove the
   source from the reporter, run one sync to clear affected slots, then remove
   the tool's sharing grant.
5. Run `py -3 -m voice_harness.kindroid_reports` to synchronize once. Add
   `--watch` to check every five minutes. Use one watcher per checkout.
   Stop the watcher to pause outgoing updates. Previously sent slots expire
   on their own. An ambiguous delivery blocks further sends for that destination.
   Check App activity and reconcile the reported version first. Then run
   `py -3 -m voice_harness.kindroid_reports --resolve VERSION` with the
   reported number. The next sync replaces or clears all six slots.

### Manage reports in Monitor

Open **Chat → Kin Tell**. If your sidebar is customized, open **Modules**,
search for **Kin Tell** and open the panel there. Check the owner at the top
before editing. Monitor reads the local report store by default. To manage
the Office PC store instead, put `{"host":"office-pc"}` in the Monitor
root's `var/kin-tell-office.json`. This uses the existing trusted SSH alias
and the Office checkout at `Documents\GitHub\voice-harness`. Install the
same report modules on the owner and restart its watcher after upgrading.
Keep the webhook and receiver credentials on the owner. If Office PC is
unreachable, Monitor shows an error and does not switch to a local store.

- **Observations** shows active facts, priority, remaining lifetime and slot.
  Add a one-line note and choose a lifetime of 1–10,080 minutes. Notes start
  private. Tick **Share with Hannah** to include the note for this Kin.
  A higher priority gets space first. Editing with zero minutes keeps the
  current expiry. Deleting a receipt leaves the underlying task or alarm intact.
  A producer may replace its observations. Global observations can also be
  visible to other configured destinations.
- **Reports** compares the next six slots with the last acknowledged text.
  Expand a slot to inspect the text, size, observation count and expiry.
  Acknowledged text is a local record and can have expired on Kindroid.
- **Sources** pauses or resumes manual notes or an approved producer for
  this Kin. Pausing takes effect on the next sync. It leaves local tool
  permissions unchanged. Approve new producers in the reporter configuration.
- **Delivery** shows the last check, last acknowledgment, changed slot count
  and any unconfirmed version. Checks still update the timestamp while a
  pending claim blocks sending. **Refresh** reads the latest state. **Sync now**
  immediately sends changed slots and clears withdrawn ones. The scheduled
  watcher and manual sync use the same delivery claim. If a delivery is
  unconfirmed, follow the reconciliation steps above. The watcher can keep
  checking but cannot send again while the claim is pending.

Only the panel can write notes under `operator.manual`. Producers must use
their own source name. The panel refreshes periodically while visible.
If an edit conflicts with a producer update, cancel the edit and refresh.

### Adding observations

A local producer uses the shared store. This synthetic example explicitly
allows sharing. The operator must also grant the source in the reporter.

```python
from pathlib import Path
from time import time
from voice_harness.context_reports import ContextStore, Observation

store = ContextStore(Path("var"))
store.observe(Observation("fixture", "weather", "Light rain", int(time()), 3600, share=True))
```

Reuse a source and key to replace state. Give each event a distinct key.
Use the actual observation time in Unix seconds and a useful lifetime of up to
seven days. Sharing defaults to off. An empty audience allows any configured
destination with that source enabled. For private data set the audience to
`kindroid:` followed by the lowercase SHA-256 hex digest of the Kin ID.
No phone location or watch collection is installed by this feature.

Higher priority (0–100) and newer observations get space first. The reporter
tries to preserve placement across six generic slots of up to 1,000 characters
each. It skips observations with 30 seconds or less remaining. Each slot
expires with its earliest observation or after 24 hours, whichever comes first.
Only changed, expiring or withdrawn slots are sent. A signed batch carries
a version and timestamp. The receiver checks the destination, freshness and
signature before using `kin tell` and acknowledging the batch. Keep both
clocks synchronized. Reports are temporary context. Model visibility and
effective capacity are provider-dependent.

## Verification

Run `.\scripts\test.ps1 -Pattern 'test_hannah*.py'` with Node.js available.
Synthetic tests cover split streams, local writes, App code, phone receipts,
restart, expiry, visibility, stale data, forged requests and lost acknowledgments.
Run `scripts/test.ps1 -Pattern test_workspace.py` with the Monitor runtime
for the embedded Kin Tell controls. The panel fixture uses temporary data and
a simulated delivery.

For live acceptance, first obtain Marc's explicit approval for a disposable
conversation, the reads, service writes and temporary reports. With native
clients closed, request one synthetic task via a typed API turn and a separate
alarm via dictation. Verify one write per request, silent tags, no confirmation
prompt, visible System receipts, and phone acknowledgment. Replay and refresh
history and check counts again. For reports, publish a synthetic fact, replace
it and clear it. Check each outcome on a subsequent API turn without opening
a native client. Check all six slots separately. If approval prompts recur or
API replies cannot use reports, keep reporting disabled. Remove test records
only within the approved scope.
