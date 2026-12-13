# Voice Harness remediation and acceptance

2026-12-13 · Windows worktree based on `6ebbdd5`

The [repository](CODE_REVIEW.md) and [test](TEST_REVIEW.md) reviews describe the original checkout. This record maps their findings to the changes in the worktree. See [ADR-081](docs/adr/081-durable-operator-intent.md) for boundaries and [the operator guide](docs/operations.md#upgrade-and-verification) for rollout, recovery and private storage.

## Before rollout

* Upgrade the host, clients, Office workers and Hannah Tasks integration together. The changed commands require a revision and a submission or turn identifier where applicable. A stale manual task needs fresh approval. Reinstall the Office OCR package to include its extracted runner.
* Check outstanding deliveries against the original provider and remote stops against the original worker. A local cancellation record alone cannot prove that another machine has stopped. Older Office receipts without an owner remain inaccessible through the network.
* Keep model and device acceptance separate from fixture results. Do not treat offline success as approval to send live data, deploy the bridge or change existing installations.

## Findings and changes

| Review | Implementation and evidence |
|---|---|
| 01 · Task authority | [TaskStore](src/voice_harness/task_store.py) binds manual Run to the resulting revision, project, operation and rules. [TaskRunner](src/voice_harness/task_runner.py) checks this in the selection transaction. [Task tests](tests/test_tasks.py) change the kind and repository, inject authority fields into a plan and check production patch admission. |
| 02 · Delivery review | [Application](src/voice_harness/application.py) exposes the exact turn in controls. Qt and Monitor return it with the check. A second acknowledgement for the first of two pending turns leaves the second in place. |
| 03 · Destination | The host checks a digest of session ID, configuration and applicable completion route before admission. [Application tests](tests/test_application.py) switch the same session from local to cloud before text and Call. The desktop, phone browser and Android carry the displayed revision. |
| 04 · Submission recovery | [SessionStore](src/voice_harness/session_store.py) commits the turn and receipt together and rejects conflicting reuse inside the write transaction. [Session tests](tests/test_sessions.py) exercise real operator dispatch, retry, owner mismatch, changed content and restart. Monitor keeps a pending ID and digest for the tab. Android retains its pending request across restarts. |
| 05 · Office ownership | [ReviewWorker](src/voice_harness/review_server.py) checks the source on lookup, submit and cancel. Non-loopback startup checks Tailscale inventory. [Review tests](tests/test_review.py) exercise same-ticket requests by another caller before and after restart. Address enrollment is a deployment dependency. |
| 06 · Cloud accounting | [TaskWorkers](src/voice_harness/task_workers.py) explicitly grants the saved input and marks the request and worker as cloud-enabled. [Harness](src/voice_harness/harness.py) charges one signed-in dispatch at claim and honors explicit budgets. Counters are process-local. Zero estimated incremental subscription cost is an accounting choice. |
| 07 · Shutdown | [Worker](src/voice_harness/node_worker.py) closes admission, tracks executions and eviction, waits within a deadline and reports an error if cleanup remains unconfirmed. [Node tests](tests/test_node_placement.py) also cover thread-start failure. |
| 08 · Remote cancellation | [Node adapters](src/voice_harness/node_adapters.py) persist the parent and child mapping, validate identities and check stop receipts. Restart surfaces outstanding tickets in Monitor. [Maintenance](src/voice_harness/maintenance.py) records an exact manual check. Missing Office confirmation leaves the task under Needs you. |
| 09 · Discovery | [Placement](src/voice_harness/placement.py) checks snapshot age on return, including failed refreshes. Stale data can remain visible without admitting new work. |
| 10 · Parallel work | Remote-only waits can overlap local compute. Per-node dispatch limits and a total limit bound concurrency. The task runner tracks independent Office and primary attempts. [Harness tests](tests/test_harness_contract.py) hold a dispatch while local work finishes. Task tests cancel one of two active attempts. |
| 11 · Call memory | [CompletionOperation](src/voice_harness/completion_work.py) reserves incremental local call RAM under automatic and pinned routes. [Tests](tests/test_completion.py) cover both and an already-reserved typed turn. |
| 12 · Cooldown | [SendCooldown](src/voice_harness/provider.py) shares a SQLite deadline by hashed destination across bundle users, retaining a monotonic floor in memory. An unreadable cooldown blocks sending. [Call tests](tests/test_call.py) replace the cooldown instance after a synthetic 429 and count POST attempts. |
| 13 · Workspace lifetime | [Workspace jobs](src/voice_harness/workspace_jobs.py) owns native Monitor graph builds, OCR and Supernote work through same-user IPC. The client owns selection and previews. [OCR tests](tests/test_workspace_ocr.py) reconnect through another client, check the Office manifest and cover interrupted conversion. |
| 14 · Separation | [Task commands](src/voice_harness/task_commands.py), [Hermes workflow](src/voice_harness/hermes_workflow.py), [session projections](src/voice_harness/session_paging.py), [model identity](src/voice_harness/model_offer.py) and [snapshot reading](src/voice_harness/review_snapshot.py) are independent of their previous transport or UI modules. Completion history uses durable job status. The host composes the Hermes adapter. |
| 15 · Final evidence | [Codex sessions](src/voice_harness/codex_sessions.py) save the final assistant answer independently of display history. Missing final output marks an otherwise completed task incomplete. A 32,000-character tail has explicit truncation metadata. Dependency excerpts include the job and revision. [Codex tests](tests/test_codex.py) place long progress before a final verification statement and reload the receipt. |
| 16 · Monitoring cost | [Recent work](src/voice_harness/work_store.py) uses an expression index. [State tests](tests/test_state.py) check ordering and the absence of a temporary sort. Completion polling uses text and thinking offsets, with full snapshots for older clients. Initial and terminal results still include complete data. |
| 17 · Task I/O | Indexed recovery, a read-only eligibility check, reduced summaries and a durable document queue replace repeated idle scans and full Markdown rewrites. A slow publication can finish without losing a concurrent Stop revision. Missing results are isolated. Selection still loads the dependency graph when ready work exists. |
| 18 · Storage and bridges | [Storage](src/voice_harness/private_storage.py) restricts selected files and directories. Maintenance inventories stores and can archive and trim graph history. Both public bridges enforce concurrency and request limits. [Hannah Tasks](src/voice_harness/hannah_tasks.py) checks assistant update revisions. Network exposure still depends on proxy and Tailnet configuration. |
| 19 · Record damage | Codex isolates unreadable records and blocks ownership-changing maintenance. Office marks unreadable IDs unavailable and retries terminal saves with a capped delay. A persistent storage failure holds the Office slot until storage is repaired. |
| 20 · Architecture gate | [Code Graph](src/voice_harness/code_graph_model.py) follows transitive core imports and flags cycles. [The checkout fixture](tests/test_code_graph.py) builds a temporary Git repository from the current package sources. CI separately checks the actual commit. Dynamic imports and runtime behavior require other checks. |
| 21 · Cross-client gate | [CI](.github/workflows/contracts.yml) watches scripts, integrations and mobile changes, adds portable groups, the complete Windows offline run, Android builds and a disposable alarm emulator. The checked-in workflow has not run on hosted runners during this work. |

## Test review disposition

1. The workspace menu includes Hannah Tasks. Launcher assertions are independent subtests and Markdown has a separate case.
2. Native tests wait for actual JavaScript callbacks and collect console errors. The stricter checks exposed missing fixture fields and an unsupported process-status request.
3. [The test runner](scripts/run_tests.py) rejects empty selections, duplicate case IDs, incomplete runs and unexpected all-skipped selections. Required browser groups verify the runtime. [The full driver](scripts/test-all.ps1) discovers modules and uses isolated bounded children.
4. CI groups cover shared sessions, task authority, graph policy, private transport, native panels and mobile compilation. Local execution cannot certify hosted environments.
5. The Monitor fixture fails on unknown commands. Real dispatcher and application tests check acceptance, stale commands and durable state. Synthetic provider and worker edges keep the tests offline.
6. Placement-only cases avoid the HTTP worker. Loopback fixtures wake promptly on shutdown. Shared browser helpers replace repeated polling code.
7. The phone playback policy test moved to the headless application fixture. The two measured consolidations combined delayed speech scenarios and finite mean checks. Other high-overlap scenarios remain because common lines alone do not prove equivalent failure detection.

## Verification

The Windows offline run before the CodeRabbit review selected **496 distinct case IDs across 38 modules**. **484 passed, 12 skipped, zero failures or errors**. All 44 isolated groups exited successfully. Compared with 472 cases in the original review, this is a net increase of 24. New regression checks account for the increase after the two consolidations.

| Evidence | Result |
|---|---|
| Full run | `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/test-all.ps1 -Assets ../..` from this linked worktree. The driver invokes `scripts/test.ps1` for every group. No group exceeded 60 seconds. |
| Native panels | Five workspace groups, three Codex groups and the OCR and Supernote modules completed. An earlier resize timeout passed on rerun and in the final suite. |
| Skips | Eight installed-model or Docling checks, two Windows symlink fixtures, one POSIX permission case and one IANA time-zone case. The environment had no JDK or Android SDK available for local mobile verification. |
| Static validation | The changed Python files parsed, the PowerShell parser reported zero errors, Node checked the three changed client scripts, the integration manifest and workflow parsed, and `git diff --check` passed. |
| Storage and architecture | The temporary graph fixture checked current package sources and rebuilt a trimmed commit. SQLite used the activity index without a temporary sort. A delayed Markdown write accepted a concurrent cancellation and retained its new revision. |

Earlier runs caught an unhandled fixture command, a stale mock path, Windows temporary-path aliases, a missing child-process dependency and a nested SQLite transaction. These were corrected before the successful full run.

## Remaining limits

* No fresh statement or branch percentage was measured. Two redundant methods were consolidated while regression cases increased the overall count. Behavioral assertions and a green run do not prove exact equivalence to the prior coverage baseline.
* The scheduler deliberately serializes competing local models. It has no distributed GPU quota. Benchmark simultaneous workers, warm and cold memory, first audio and stop latency on the installed machines.
* The application still coordinates multiple settings and runtime services. Monitor still polls for snapshots. The task runner retains one primary lane and one Office lane. Further decomposition or adaptive scheduling needs workload evidence.
* The inventory covers selected stores. Graph archives, task evidence, session history and unresolved claims require private operator retention. The changes do not delete historical records automatically or audit the installed filesystem.
* Verify Android builds, emulator behavior, Linux CI, real Tailnet enrollment, Office conversion and physical device behavior separately. The Windows offline run used synthetic fixtures. No live Kindroid request, installed model run, real private peer operation, or service deployment was performed.

## CodeRabbit follow-up

One deep review covered the uncommitted changes, including untracked files.
The item numbers below follow the order of the 27 comments. Fifteen items
led to changes in implementation or test logic. One proposed change already
had an implementation and gained a regression test. Eleven questions were
checked against the surrounding code. Verification after the fixes used
local tests and source inspection.

### Changes and regression checks

| Items | Resolution | Evidence |
|---|---|---|
| 3 | Retain the longest observed shared Kindroid cooldown on the process monotonic clock. | The call fixture advances wall time after a fresh instance reads the deadline. |
| 7 | Restrict the unreadable-session guard to worktree removal. Restore the metadata and restart the service before removal. | The Codex fixture preserves the damaged record and allows maintenance of a healthy session. |
| 9 | Constrain admission to one model allocation. Confirm that a second allocation cannot fit and remote dispatch can overlap. | The harness fixture also rejects a transport profile that claims model memory. |
| 12 | Use a protected per-user document lock directory shared across temporary-directory settings. Surface setup failures in the editor. | The workspace fixture changes the temporary directory while another writer holds the lock. |
| 13 | Report early service exit with the exit code and an installation check. | The service client fixture distinguishes early exit from startup in progress. |
| 14 | The store already queues the parent and dependencies before and after each change. Retain the single queue. | A new task fixture verifies the child's new state in both linked documents after incremental publication. |
| 17 | Recheck the OCR destination at admission. Keep an active conversion on its existing route. | A synthetic destination change rejects the old selection and accepts the new one without waiting for service exit. |
| 18 | Allow exact ID lookup to refresh a completed Hannah task. Keep title searches restricted to open items. | The fixture checks response fields, a stale revision, a malformed ID and reopening. Update the bridge and App manifest together. |
| 19–21 | Validate saved Hermes origins, replace invalid Unicode in replies and retain a rejection receipt so a failed local save can be retried. | The chat fixtures cover damaged storage, invalid reply text and recovery without resubmitting. |
| 23–24 | Wait up to nine seconds for an in-flight Hermes receipt during orderly shutdown. Send each follow-up with its own prompt and claim. | The fixtures exercise a late acceptance and a second turn with history. |
| 25–26 | Follow required package initializers and report missing or unparseable dependencies of core modules. Version 5 rebuilds the graph cache. | Synthetic Git commits produce exit 1 for a forbidden initializer, 2 for missing helper coverage and 0 for an unrelated skipped file. |
| 27 | Count skipped selected cases separately from skipped subtests. | Two temporary runner probes verified that mixed subtests pass and a wholly skipped selection exits nonzero. |

### Questions checked

| Items | Result |
|---|---|
| 1–2 | Android retries retain the original revision. **Resolve pending send** lets the operator clear an uncertain submission after checking delivery. A new send checks the draft against the current profile. This was verified by source inspection only. |
| 4 | The workspace server binds to loopback and checks the local host header. An insecure remote workspace origin is outside the supported configuration. |
| 5 | The parent call profile accounts for recognition and synthesis. Local completion reserves memory separately. |
| 6, 10 | The node client sends the progress offsets. The adapter verifies the returned offsets and rebuilds cumulative text before the completion callback. |
| 8 | Discovery can exceed the five-second freshness window. The sole nonwaiting caller in the decision worker handles worker unavailability and retries every half second until superseded or cancelled. A transient unavailable status is possible. |
| 11, 16 | Browser helpers load the WebEngine-dependent page inside the error capture function and resolve the page callback on each invocation, including after a window replacement. |
| 15 | The detached workspace clients retain the graph index, local OCR selection, preview and Supernote contracts. Closing a panel leaves service jobs running. |
| 22 | The headless launcher constructs the operator service and passes it to Monitor. |

### Follow-up verification

Two workspace fixtures initially timed out during renderer startup. The
readiness helper now gives each check the time remaining in its existing
deadline. The Trellis fixture waits for page load before evaluating the first
condition. Both affected groups passed targeted reruns.

An initial full run then encountered a Windows connection abort while an
unauthorized sidebar PUT was being rejected. The workspace now finishes the
403 response before allowing one bounded read of pending bytes, with a
100 millisecond timeout. It discards those bytes without parsing the request.
The original authorization assertion and the rest of the affected group
passed on rerun.

The next run passed the sidebar check and exposed a timing race in the
music panel fixture. The Add button is enabled both before opening the
picker and after cancellation. The test now waits for the native selection
event before checking the enabled button, dialog count and unchanged
playlist. All eleven cases in the affected group passed the targeted rerun.

The last full run selected 503 distinct cases in 44 groups. It recorded
490 passes, 12 skips and one fullscreen fixture failure. Three workspace
checks still used a two-second JavaScript callback limit inside a longer
startup wait. Only `tests/test_workspace.py` changed after this run. The three
checks now use the shared readiness helper. All five workspace groups passed
on rerun, with the same 54 distinct case IDs and no omissions.

**Combined result after fixes** — 491 passed, 12 skipped and zero outstanding
failures across 503 distinct cases. This combines the 39 unaffected groups
with the five rerun groups. There was no single uninterrupted green run of
the final revision. The skips cover eight installed model or Docling checks,
two Windows symlink checks, one POSIX mode check and one unavailable time
zone database. Static checks covered Python parsing, the PowerShell test
drivers, workflow YAML, the Hannah App script and manifest, and Git whitespace.
Android and live provider or device acceptance remain unverified.
