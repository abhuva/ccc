# Voice Harness repository review

**Reviewed commit** 6ebbdd52395d606a1a48dc4ab026b029b612306a · 13 December 2026 · Windows worktree

## Verdict

Keep the headless voice host, the separate Codex service and the small capability adapters. **Fix the binding between user intent and executed work before adding more unattended work or more operators.** A queued Office review can become a Codex patch after an edit. A repeated delivery acknowledgement can clear a different unresolved turn. A client can submit a draft to a session whose destination has changed. These are the most consequential gaps I found.

The current system is a **single-operator host with placement for selected capabilities**. It supports multiple execution nodes. One host still serializes most background work, several workflows make independent admission decisions, and some jobs live only as long as Monitor. Adding a third machine will help when an eligible model is available there. It will do little for a queue blocked behind a remote report or for work owned by a closed Monitor.

### Fix order

| Priority | Findings | Outcome to require |
|---|---|---|
| High, before expanding automation | [01](#01), [02](#02), [03](#03), [04](#04) | Changes of task, recipient or session invalidate old authority. Repeated commands identify the same effect. |
| High for multiple callers | [05](#05) | Each Office report has an authenticated owner. |
| Medium, before scaling out | [06](#06)–[12](#12) | Explicit cloud policy, reliable shutdown and cancellation, bounded scheduling and trustworthy resource reservations. |
| Medium, before more workspace workflows | [13](#13)–[18](#18) | Independent workflow ownership, smaller application contracts, bounded I/O and data retention. |
| Engineering follow-up | [19](#19)–[21](#21) | Recoverable service state, effective architecture checks and repeatable verification. |

High means a plausible action against the wrong destination, disclosure across a trust boundary or loss of a required operator check. Medium means a meaningful availability, resource, correctness or operational risk. Priority assumes the documented single trusted deployment. Multiple independent users would raise the priority of several permissions issues.

**Evidence.** “Reproduced” marks behavior observed with temporary synthetic characterization tests. Other findings follow from the cited code paths. Risks dependent on deployment, concurrency or load are identified as such. Paths below are relative to [src/voice_harness](src/voice_harness/) unless a repository directory is given. Line numbers refer to the reviewed commit. The [verification section](#verification) records scope and limits.

## What actually runs where

| Owner today | Decisions and effects | Assessment against the [design](docs/harness/README.md) |
|---|---|---|
| Headless host | [__main__.py](src/voice_harness/__main__.py) 100–153 takes installation locks, creates Application, Monitor IPC, optional phone gateway, task and Bases runners. | Real headless entry point. Desktop widgets are unnecessary. Task intake and indexing still require the voice host and its startup dependencies. |
| Call workflow | [call.py](src/voice_harness/call.py) 26–174 controls turn order. [call_runtime.py](src/voice_harness/call_runtime.py) 64–209 selects devices and workers. [exchange.py](src/voice_harness/exchange.py) 20–124 handles typed and voice delivery. | Strongest example of a replaceable workflow. Keep one orchestrator for desktop and phone. |
| Harness | [harness.py](src/voice_harness/harness.py) 69–165, 219–407, 456–495 and [work_store.py](src/voice_harness/work_store.py) own foreground, background and turn claims. | Durable transitions and scoped artifacts are useful. Foreground, child, background and remote jobs follow different admission and cancellation paths. |
| Placement and node worker | [placement.py](src/voice_harness/placement.py) 48–125, 181–253, 372–429 and [node_worker.py](src/voice_harness/node_worker.py) 434–565. | Up to eight configured peers. Automatic placement ranks compatible offers using warmth, capacity, latency and local preference. A worker reserves before input, checks repeated input and associates a claim with a caller. No cluster-wide queue or shared capacity ledger. |
| Monitor process | [workspace_app.py](src/voice_harness/workspace_app.py) 128–161, 498–613 and Trellis JS. | A client of the voice and Codex services, a second application host for documents, task edits, graph builds, OCR, music and imports. Closing a panel, closing Monitor and stopping the host have different effects. |
| Other services | Codex App Server sessions, Pi review, Office OCR over SSH, Hermes, Hannah Tasks and the alarms bridge. | Separate transports have sound reasons. Ownership, timeouts, receipts and permission checks vary across services. Android owns alarm schedules and foreground call audio. |

**Keep these safeguards.** The connector persists a sending claim and records confirmation before removing it. Startup reconciles confirmed turns. Phone submission receipts share a transaction with the turn. Worker reservations reject mismatched inputs. Codex background threads restrict integrations and verify effective MCP status. Bases uses read-only query connections and revision checks. The browser builds session Markdown with DOM text and the OCR preview reconstructs allowed elements. Preserve these behaviors as regression tests during extraction. See [ADR-049](docs/adr/049-authenticated-local-services.md), [ADR-050](docs/adr/050-durable-session-receipts.md), [ADR-053](docs/adr/053-markdown-inbox-and-task-orchestration.md) and [ADR-063](docs/adr/063-headless-markdown-bases.md).

## Findings

<a id="01"></a>
### 01 · High · A queued Office review can turn into a Codex patch

**Reproduced.** [task_store.py](src/voice_harness/task_store.py) 321–348, 396–412, 470–486 · [task_runner.py](src/voice_harness/task_runner.py) 180–222, 228–242 · [task_workers.py](src/voice_harness/task_workers.py) 60–111 · [tasks.js](src/voice_harness/workspace_web/tasks.js) 307–327, 411–422.

Run saves a Boolean. Editing a ready task preserves it. At pickup the runner derives the worker from the latest kind and reads the current rules. A fixture requested a report with automatic work disabled, edited it into a feature and changed the repository under the same project name. The next attempt was a **patch in the new repository**. No worker was invoked. The real patch path grants Codex access to the brief and accepted evidence. Even without changing the repository, the change in worker alone matters. The host can be stopped while these edits happen.

Save an explicit run request with kind, execution-relevant task revision, repository identity, policy revision, intended recipient and any approved paths. Invalidate it on relevant edits, including changed dependencies or evidence. Compare at claim time in the same transaction. Keep note-only updates harmless. For automatic work, require a matching project and repository authorization and make the scope of a settings change visible.

**Regression test** — Repeat the fixture with report → feature, repository-only changes, changed report paths and an unrelated progress note. Only the last should retain the original request.

<a id="02"></a>
### 02 · High · Delivery review acknowledges whichever claim is oldest

**Reproduced.** [state.py](src/voice_harness/state.py) 142–171 · [application.py](src/voice_harness/application.py) 219–229, 948–960 · [sessions.js](src/voice_harness/workspace_web/sessions.js) 57, 109–110 · [monitor_operator.py](src/voice_harness/monitor_operator.py) 89–90.

Phone recovery intentionally permits multiple uncertain sends under [ADR-020](docs/adr/020-phone-delivery-and-replay.md). The UI gets a provider label and submits an argument-free acknowledgement. The host looks up the oldest claim again. With two uncertain turns for the same provider, the displayed instruction stayed identical after the first acknowledgement. A second identical command cleared the second claim. Two Monitor instances can act on the same stale display. The selected session need not own either claim.

Return the pending turn ID, session, destination label, time and a private local preview. Require the exact reviewed ID and an uncertain state. Treat stale commands as already handled or request refresh. Keep the existing confirmation-first recovery ordering and support older claims without a session record. Surface persistence failure to the command caller.

**Regression test** — Two clients acknowledge A while A and B are pending. B must survive both commands and a restart.

<a id="03"></a>
### 03 · High · A stale draft or call can use a newly selected cloud destination

**Static finding.** [application.py](src/voice_harness/application.py) 270–295, 364–371, 417–467 · [session_store.py](src/voice_harness/session_store.py) 232–250, 297–301 · [session_runtime.py](src/voice_harness/session_runtime.py) 60–78 · [sessions.js](src/voice_harness/workspace_web/sessions.js) 37–46, 96–106 · [phone_chat.py](src/voice_harness/phone_chat.py) 83–112.

A client can display a local profile, prepare a draft and submit after another client switches the same session to a cloud API. Send and Call carry the session ID without the effective configuration revision. The host reads the current configuration. The desktop retains a draft across profile changes within one session. Applying an edited profile can even preserve its ID and label. The compatible API includes recent completed exchanges. The [guide](docs/operations.md#reply-profiles) explicitly permits this history when the operator chooses that API. The gap is proving the initiating client saw that choice. Imported Kindroid history is stored separately and excluded from this query.

Issue an opaque revision for the effective session configuration. Include it in views and new Send and Call commands on every client. Under the application lock, reject stale revisions before creating a turn or opening the microphone. Preserve the draft and show the destination change. Look up existing submission receipts first so recovery remains possible after a profile change.

**Regression test** — Change local to cloud between rendering and submitting, then repeat with a same-name endpoint edit. Assert zero outbound traffic and no pending turn.

<a id="04"></a>
### 04 · High · Submission recovery differs across desktop and phone

[monitor_ipc.py](src/voice_harness/monitor_ipc.py) 53–82, 135–158 · [workspace_app.py](src/voice_harness/workspace_app.py) 613–623 · [monitor_operator.py](src/voice_harness/monitor_operator.py) 76–77 · [session_store.py](src/voice_harness/session_store.py) 50–52, 245–262 · [PhoneSubmission.java](android/app/src/main/java/com/voiceharness/hannah/PhoneSubmission.java) 16–63 · [HannahActivity.java](android/app/src/main/java/com/voiceharness/hannah/HannahActivity.java) 438–448, 500–525.

* Desktop sends only ID and text. A lost IPC response after acceptance leaves the draft visible. After a successful turn or confirmation clears the delivery gate, a manual retry creates a new turn. The 2.5-second IPC deadline and the generic connection error cannot establish whether the host accepted it.
* Android retains a request ID. The host scopes it by Serve login, session and ID. Android persists origin, session, ID and text. If the Serve login changes on the same device, the receipt lookup can miss and the UI explicitly recommends retrying. The same request can then be accepted under the new login.

These are manual duplicate-send risks. I found no automatic replay of the provider POST. Generalize the atomic phone receipt to all clients. Use a stable opaque caller identity, bind a submission ID to its original owner, reject conflicting reuse without revealing another user's message, and distinguish an unknown outcome from a confirmed rejection. For a legacy client lacking an ID, require explicit reconciliation after an ambiguous response.

**Regression test** — Drop the response after commit, finish the turn, restart, then retry from desktop and phone, including a changed login. Count provider calls with a synthetic connector.

<a id="05"></a>
### 05 · High with multiple callers · Office Pi receipts lack caller ownership

[review_server.py](src/voice_harness/review_server.py) 68–97, 130–152, 191–209, 222–238 · [node_worker.py](src/voice_harness/node_worker.py) 456–463, 542–555, 704–737.

Pi authenticates a shared key and allowed address, supports multiple clients and returns stored receipts including scope and completed reports. Inspection uses only the job ID. Cancellation checks the supplied scope but stores no caller identity. An already authorized second caller that knows a job ID can see its report and scope. This is a separation issue inside an enrolled deployment. It does not imply public access or predictable IDs.

Bind each durable receipt, including cancellation-before-submit, to an enrolled principal. Enforce ownership on submit, inspect and cancel, including after restart. Prefer distinct revocable credentials per host. Keep older ownerless records available only for explicit local recovery. Test two approved principals with one known fixture ID, conflicting input, restart and late submission.

<a id="06"></a>
### 06 · Medium · Cloud authorization and accounting disagree for Codex tasks

[task_workers.py](src/voice_harness/task_workers.py) 82–111, 239–284 · [work_types.py](src/voice_harness/work_types.py) 49–67 · [harness.py](src/voice_harness/harness.py) 42–46, 344–365 · [admission.py](src/voice_harness/admission.py) 89–102.

The patch adapter checks an explicit cloud grant. Both its request and worker nevertheless default to local execution. The harness therefore skips its remote budget check and charge. The durable job classification cannot reliably answer which inputs left the machine. This is separate from the restricted worktree sandbox. The operator can authorize Codex through the existing task rules.

Represent the execution machine and permission to send data onward as separate fields. Include the approved provider, purpose and input references in the claim. Apply an explicit budget policy for signed-in Codex work. Simply flipping the cloud flag would block it under the current unknown-budget defaults. Test a disallowed grant, exhausted budget and allowed dispatch through the real task adapter. Compare [test_harness_contract.py](tests/test_harness_contract.py) 140–158 with the fake worker in [test_tasks.py](tests/test_tasks.py) 20–48.

<a id="07"></a>
### 07 · Medium · Worker shutdown can report success with running claims

**Reproduced.** [node_worker.py](src/voice_harness/node_worker.py) 167–168, 548–566, 669–681 · [residency.py](src/voice_harness/residency.py) 103–112.

Submission starts a non-daemon model thread and drops the thread handle. Close sets stop flags, waits for the janitor and evictions and calls unload. A synthetic model paused inside execute still had a running receipt when close returned normally. The native unload path evicts idle models and skips borrowed ones. A non-cooperative job can keep the process alive. Also, submit can start a previously reserved job during shutdown, and thread startup failure removes the warm bookkeeping entry without disposing the resident model.

Track the active executions under the worker condition. Close admission and submission first, settle unused reservations, signal active jobs and wait to a common deadline. Report outstanding job IDs if cleanup cannot be confirmed. Restore a warm entry or dispose it on thread-start failure. Test blocked execution, submit racing close, failed thread creation and double close.

<a id="08"></a>
### 08 · Medium · The host loses the remote job identity and cannot prove cancellation

[node_adapters.py](src/voice_harness/node_adapters.py) 23–84, 114–123 · [node_worker.py](src/voice_harness/node_worker.py) 339–347, 633–667 · [review.py](src/voice_harness/review.py) 95–102 · [task_runner.py](src/voice_harness/task_runner.py) 338–352.

Each remote operation gets a fresh ID. That is useful for multiple chunks within a turn. It replaces the harness job ID without recording the parent-to-child mapping in the durable queue. On exit the caller sends a single DELETE with a half-second timeout and ignores transport errors. The worker may have only set a stop flag. A disconnected host can release its slot while remote compute continues. The deadline also sets a cooperative flag. Pi reports an unconfirmed stop through progress, but the normal task cancellation branch can overwrite that with “The attempt stopped.”

Persist a small dispatch record containing parent job, attempt, child ticket, node identity, capability, deadline and last acknowledged state. Separate terminal-result disposal from cancellation. Track “stop requested” and “stop unconfirmed” until observed terminal or explicitly reconciled. Preserve ephemeral speech data and never replay uncertain provider effects. Test loss of the DELETE response and restart between reservation and completion. Use the existing Codex stop-confirmation path as a model.

<a id="09"></a>
### 09 · Medium · Status freshness is bounded on one failure path only

[placement.py](src/voice_harness/placement.py) 154–179, 212–253, 262–271, 372–429 · [node_protocol.py](src/voice_harness/node_protocol.py) 88–101, 431–439.

Individual probe failures retain only a small number of recent observations. When the discovery future itself fails, refresh keeps the entire previous snapshot. After waiting up to 12 seconds, the selection path can return that old snapshot without checking its age. A nonwaiting caller can use it immediately. Pinned selection also omits the failed-offer and stale-completion checks used by Automatic. A reservation still has to succeed before model input is sent. The direct risk is avoidable waiting and selection from obsolete information.

Separate last-known display state from eligibility. Enforce an age limit and a consistent failure policy at selection for all callers. Keep operator-pinned destinations fixed. On automatic routes, consider another approved candidate only after a definite pre-execution refusal, under one latency budget and before fixing speech placement for a call. Test repeated discovery exceptions, a failed pinned offer and a busy first choice. Preserve [ADR-017](docs/adr/017-tailnet-model-placement.md) retry semantics.

<a id="10"></a>
### 10 · Medium · One remote wait blocks unrelated background work on every node

[harness.py](src/voice_harness/harness.py) 84–89, 327–366 · [task_runner.py](src/voice_harness/task_runner.py) 126–165, 267–286 · [review.py](src/voice_harness/review.py) 41–48, 55–91 · [bases_index.py](src/voice_harness/bases_index.py) 451–480.

The harness refuses any second background job while its background dictionary is nonempty. The task runner also tracks only one future. A remote Office review holds the host slot through polling despite declaring zero incremental model RAM locally. A local Bases batch or scoring job cannot use otherwise idle capacity. A task waiting behind a different background job can reach its own capacity timeout. This is conservative and easy to reason about, but limits the benefit of additional nodes.

Introduce small execution limits keyed by node and scarce resource. Separate waiting for remote I/O from owning local CPU, RAM or GPU capacity. Preserve the single foreground call. First fix aggregate CPU and accelerator accounting, since the current checks rely on serialization. Then prove a remote report and a local index batch overlap while two jobs contending for one GPU remain serialized. Measure call start and first-audio latency under both conditions.

<a id="11"></a>
### 11 · Medium · Local completion RAM during calls depends on the route spelling

[call_runtime.py](src/voice_harness/call_runtime.py) 24–36 · [application.py](src/voice_harness/application.py) 312–347, 463–468, 633–636 · [session_runtime.py](src/voice_harness/session_runtime.py) 89–110 · [completion_work.py](src/voice_harness/completion_work.py) 129–147 · [harness.py](src/voice_harness/harness.py) 137–165, 199–217.

Typed local turns get a completion estimate. An Automatic voice turn resolving locally adds a temporary RAM reservation. A voice turn explicitly pinned to the same local machine calls generate directly under the speech call profile. Calibration can cover some historic peaks, but its basis omits the selected completion model. Managed runners independently check live capacity in [local_llama.py](src/voice_harness/local_llama.py) 103–117. That covers part of the risk while leaving the harness unaware of pending demand during load.

Reserve the incremental cost once after the physical target is resolved. Track what the parent already covers so typed turns do not double count. Distinguish cold loads, external servers and observed residency. Test pinned and Automatic placement with the same model, a first call, a model switch and a competing memory allocation.

<a id="12"></a>
### 12 · Medium · Kindroid send cooldown disappears on host restart

[provider.py](src/voice_harness/provider.py) 107–112, 220–255, 292–314 · [application.py](src/voice_harness/application.py) 118, 349–351 · [settings.py](src/voice_harness/settings.py) 49.

History persists its next allowed time in the shared speech bundle. A send rejection with HTTP 429 stores its deadline in an application dictionary using a monotonic clock. Restarting, or switching to another checkout sharing that bundle, loses the send cooldown. A new operator-initiated send can leave too early. The history guard itself remains intact.

Persist a distinct send deadline under a nonsecret destination fingerprint in the shared bundle. Use atomic replacement, wall time across restarts and monotonic elapsed time within the process. Preserve the longest applicable deadline and the existing no-retry behavior. Exercise numeric and date-form Retry-After with two sequential host instances using one temporary bundle.

<a id="13"></a>
### 13 · Medium · Long-running workspace jobs depend on Monitor lifetime

[workspace_app.py](src/voice_harness/workspace_app.py) 128–161 · [workspace_ocr.py](src/voice_harness/workspace_ocr.py) 19, 33–105, 192–222, 242–305 · [office_ocr.py](src/voice_harness/office_ocr.py) 241–267 · [code_graph_worker.py](src/voice_harness/code_graph_worker.py) 71–96 · [supernote_import.py](src/voice_harness/supernote_import.py) 37–45.

Monitor owns leases, threads and cancellation for graph builds, OCR and Supernote. Quitting Monitor requests cancellation. Office OCR imports its runner from the workspace module which imports the Office adapter. This is the one import cycle Code Graph found. The lazy import avoids an immediate startup failure. [ADR-061](docs/adr/061-committed-code-graph.md), [ADR-069](docs/adr/069-local-monitor-ocr.md) and [ADR-077](docs/adr/077-route-ocr-to-office-pc.md) document deliberate local choices. They diverge from the broader goal of independent long-running jobs.

Extract the conversion runner first. Have the two adapters import it. Move work that must outlive Monitor to a headless job owner with start, status, cancel and result commands. Keep native selection and preview in Monitor. Preserve SSH, source checksums, model revision, GPU lease and private export handling. Explicitly document UI-lifetime operations such as local playback. Test closing a panel, exiting Monitor, restarting the job owner and reconnecting during an Office conversion separately.

<a id="14"></a>
### 14 · Medium · Business policy is split across transport, controller and UI

[application.py](src/voice_harness/application.py) 100–217, 659–724 · [workspace_app.py](src/voice_harness/workspace_app.py) 498–613 · [monitor_service.py](src/voice_harness/monitor_service.py) 22–30, 197–238 · [hermes_run.py](src/voice_harness/hermes_run.py) 7–30, 230–304, 371–435 · [local_file_updates.py](src/voice_harness/local_file_updates.py) 10–31.

Application has 68 methods. It serializes foreground operations, constructs providers, edits settings, assembles client pages, maintains presentation state and infers completion success by comparing a display string with result.status(). A change to wording can therefore affect whether history is remembered. The workspace HTTP handler coordinates edit permissions, task intake and Markdown publication. Hermes owns its own claim, persistence and polling through Qt and is constructed by MonitorService inside the host. The task store imports a Qt lock through local file updates. Headless execution works today. Replacing the client, event loop or platform still touches workflow code.

Start with a typed operation result carrying terminal state, reason and result reference. Move snapshot formatting to client projections. Extract session commands, speech configuration and task/document commands around existing stores. Preserve offline task editing via a shared Python command layer callable from both processes. Keep the application lock around short state transitions. Inject file locks, timers and device readings at composition boundaries. Test completion history with a changed display label and run task selection without Qt.

<a id="15"></a>
### 15 · Medium · Codex background results are derived from a bounded display

[codex_activity.py](src/voice_harness/codex_activity.py) 3–5, 21–24, 53–73 · [codex_sessions.py](src/voice_harness/codex_sessions.py) 666–714 · [task_workers.py](src/voice_harness/task_workers.py) 293–299 · [task_runner.py](src/voice_harness/task_runner.py) 207–208, 354–370.

The service builds the durable task summary by joining assistant items retained for display, then bounding the result to 6,000 characters again. Earlier progress can displace the final outcome, failed checks or blocker. Downstream work uses the first 1,400 characters of each accepted summary, with an overall 2,400-character cap. Storage-before-publication is sound, yet the saved evidence can be a prefix of progress.

Capture a final task result independently of the activity view. Store the final response, verification outcome, base revision, worktree and explicit truncation metadata. Give downstream work an operator-approved summary or bounded reference. Test lengthy early updates followed by a short final failure, and verify identical saved evidence across reconnects.

<a id="16"></a>
### 16 · Medium · Monitoring cost grows with total work history and reply length

**Measured for SQLite.** [work_store.py](src/voice_harness/work_store.py) 78–84 · [monitor.py](src/voice_harness/monitor.py) 26–40 · [monitor_ipc.py](src/voice_harness/monitor_ipc.py) 107–117.

The recent-jobs query returns 50 rows but sorts by a computed active-state expression and descending row ID. In a temporary SQLite database the query plan reported **SCAN work** and **USE TEMP B-TREE FOR ORDER BY**. Median wall time for 11 calls to WorkStore.recent was **1.66 ms at 1,000 rows and 36.06 ms at 100,000 rows**. All rows were synthetic completed jobs with tiny requests. The measurement includes opening the connection. It is a scaling example, not a production latency estimate. The one-second refresh runs on the same Qt loop as control requests, including when Monitor is disconnected.

Use an index matching the priority expression and ordering, or two bounded indexed reads for live and recent terminal work. Verify the plan and the ordering with mixed states. Consider refreshing expensive diagnostics only with subscribers.

**Additional static cost.** [node_worker.py](src/voice_harness/node_worker.py) 633–647 accumulates full text and thinking strings. [node_adapters.py](src/voice_harness/node_adapters.py) 90–97 polls roughly every 150 ms plus transport time. [completion_work.py](src/voice_harness/completion_work.py) 83–115 compares repeatedly transmitted prefixes. [workspace.js](src/voice_harness/workspace_web/workspace.js) 167–200 also polls three endpoints at 400 ms while live and one second while visible and idle. [monitor_operator.py](src/voice_harness/monitor_operator.py) 30–57 assembles session, models, scoring, completion and Hermes together. For constant generation speed, retransmitted text grows roughly quadratically with duration until the cap. Use sequence cursors, bounded deltas and a full snapshot on reconnect. Benchmark bytes per generated character and p95 Stop latency with a long synthetic reply.

<a id="17"></a>
### 17 · Medium · Task progress competes with full-store reads and Markdown writes

[task_store.py](src/voice_harness/task_store.py) 157–177, 294–311 · [task_documents.py](src/voice_harness/task_documents.py) 29–53 · [task_runner.py](src/voice_harness/task_runner.py) 117–165, 180–225, 297–336 · [workspace_app.py](src/voice_harness/workspace_app.py) 582–611.

An idle pass loads all task JSON for recovery and again for selection. Selection uses an immediate write transaction. Even the summary view decodes all bodies, including old results, before dropping fields. Markdown publication holds the SQLite writer while generating and comparing files for every task by default. Each generated document also scans the full task collection for subtasks and dependents, making a full publication quadratic in task count even for a sparse graph. Storage latency can block edits and cancellation during those writes. There is also a correctness consequence. If a durable result artifact is missing, read_result can raise OSError. The runner's outer loop catches it and retries the same completed future before scanning or selecting another task. A permanently missing file can stall unrelated work.

Index state, priority, request and attempt ID separately. Recover unfinished attempts on startup or explicit reconciliation. Build child and dependent lists once per revision. Publish changed documents and affected neighbors through a revisioned queue, performing file I/O outside the task write transaction. Treat an unavailable artifact as a bounded recovery problem for its own attempt. Test a missing completed result followed by a ready task and a slow document directory during Stop.

<a id="18"></a>
### 18 · Medium · Private data retention and network exposure vary by module

[private_storage.py](src/voice_harness/private_storage.py) 16–29 · [catalog.py](src/voice_harness/catalog.py) 21–61 · [state.py](src/voice_harness/state.py) 10–16, 105–120 · [session_store.py](src/voice_harness/session_store.py) 35–80 · [task_store.py](src/voice_harness/task_store.py) 126–165, 233–291 · [code_graph.py](src/voice_harness/code_graph.py) 107–135, 180–203.

OCR and Supernote explicitly protect private directories. Session databases, archived inboxes, task briefs, artifact copies and graph snapshots rely more heavily on the installation directory. The scope of local access depends on its actual permissions. No installed permissions were inspected. Hiding files from Git provides no retention policy. The graph lists 100 snapshots but stores complete JSON per commit. This commit's graph alone occupied 5,305,607 bytes of JSON before SQLite overhead and the separate parse cache. Cancelled or abandoned work can leave input and result copies behind.

Create dedicated private storage roots per data class. Check existing files, sidecars and backups. Never change permissions across an entire shared checkout. Add a dry-run inventory by type, age, bytes and references. Retain active jobs, unresolved effects and referenced evidence. Give the operator explicit archive and purge controls for private records. Bound reproducible caches separately.

**Private network boundary.** The documented deployment has intentional public routes. Keep this distinction explicit in setup and diagnostics.

| Interface | Effective trust and decision |
|---|---|
| Phone and browser | [phone_server.py](src/voice_harness/phone_server.py) 51–64, 116–150 verifies the Serve proxy, login and browser origin where applicable. [ADR-025](docs/adr/025-phone-serve-identity.md) grants the shared session store to admitted users. Restrict Serve access to operators. If adding another person, decide session-level access before enrollment. |
| Model worker and Pi | [node_protocol.py](src/voice_harness/node_protocol.py) 88–101, 334–364 uses HTTP over loopback or the configured private network. [node_worker.py](src/voice_harness/node_worker.py) 791–800 checks the local Tailnet binding. [review_server.py](src/voice_harness/review_server.py) 24–28, 222–238 checks an address range. Reuse an enrolled peer and interface check for Pi. A matching numeric range alone does not establish a peer identity. Keep capability grants distinct from permission to edit defaults. |
| Personal tasks and alarms | [ADR-075](docs/adr/075-local-hannah-tasks.md) and [alarm setup](docs/hannah-alarms.md) put the Kindroid App endpoints behind public Funnel. The operator and phone endpoints use separate keys and private Serve routes. Keep public routes limited to these specific operations. [hannah_tasks_http.py](src/voice_harness/hannah_tasks_http.py) 23–39, 70–86 and [office_bridge.py](integrations/kindroid/hannah-alarms/office_bridge.py) 175–222 use threaded handlers with body limits and timeouts but no explicit concurrent-handler ceiling. Add bounded ingress, rate limits and overload tests. A strictly private deployment would need to disable or replace the public integrations. |
| Android and assistant writes | [DeviceAlarms.java](android/alarms/src/main/java/com/voiceharness/alarms/DeviceAlarms.java) 82–121, 187–219 saves a receipt with schedule state and rejects obsolete alarm versions. Preserve that design. [hannah_tasks.py](src/voice_harness/hannah_tasks.py) 99–141 checks revisions only when supplied, and find omits revisions. A delayed assistant edit can overwrite a newer operator edit. Return and require a revision for assistant updates, with a stale-edit response and a two-client test. |

<a id="19"></a>
### 19 · Medium · One damaged record can disable a service

[codex_sessions.py](src/voice_harness/codex_sessions.py) 79–84, 269–299 · [review_server.py](src/voice_harness/review_server.py) 36–61, 110–128.

Codex startup decodes every matching session file and constructs a session without per-record error handling. Pi reads every receipt and rewrites active ones during startup. A truncated file, missing field or failed recovery write can prevent unrelated sessions or jobs from loading. Pi also retries a failed terminal save every 250 ms indefinitely while retaining the active slot. This protects the terminal result but can leave the worker busy with little explanation.

Validate records independently. Mark damaged IDs unavailable and retain the original evidence. Block destructive cleanup if ownership is uncertain. Expose degraded storage status, use bounded backoff and provide a recovery operation. Never infer that a missing receipt means an earlier effect is safe to repeat. Test one invalid record beside a healthy one, plus failed writes before and after restart.

<a id="20"></a>
### 20 · Engineering · Code Graph provides a useful baseline with a narrow policy

The checkout was clean. I indexed HEAD with the repository CLI using `python -B -m voice_harness.code_graph --check HEAD` with src on PYTHONPATH. The graph reported **214 Python files, 3,459 symbols, 560 internal production import edges, zero configured boundary violations and two findings**. Both findings describe the same cycle in [13](#13). The graph data was generated in this worktree under the ignored var directory.

| Module | Distinct outgoing production imports | Review interpretation |
|---|---:|---|
| workspace_app | 28 | Composition plus HTTP routing and command coordination |
| application | 22 | Foreground control, configuration and presentation projections |
| node_worker | 20 | Transport, claims, resource accounting and native execution |
| task_workers | 15 | Dispatch depends on service implementations and a CLI helper |
| call_runtime | 14 | Expected adapter composition, a useful place for dependencies |

[code_graph_model.py](src/voice_harness/code_graph_model.py) 12–25, 190–213 guards seven modules by name against a small direct-import list. The adapter list includes phone and audio_devices, while current code uses phone_server, phone_audio, microphone and others. For example, task_runner → task_store → local_file_updates → PyQt6 is outside the check. The graph reports cycles, yet [code_graph.py](src/voice_harness/code_graph.py) 318–336 uses only boundary and incomplete-core findings to determine failure. Import relationships also miss process lifetime, SQL ownership and the semantics of JSON commands.

Expand the rules around actual roles. Allow composition roots to import adapters. Prevent workflow policy from depending on concrete clients, platform utilities and HTTP handlers. Include indirect paths, distinguish lazy imports and baseline existing exceptions by owner. Move committed_snapshot from review_cli to a reusable Git adapter and shared protocol constants out of service implementations. Add negative fixtures for each rule. Fail CI on new cycles and violations. Test JS, Android and Python contracts with shared versioned messages.

<a id="21"></a>
### 21 · Engineering · CI misses cross-client regressions and the native suite currently fails

[.github/workflows/contracts.yml](.github/workflows/contracts.yml) runs nine selected Python modules on Windows and Ubuntu. Its path filter omits Android, integrations and scripts. It does not run the graph check, sessions, task orchestration, native workspace, phone or Codex suites. [scripts/test.ps1](scripts/test.ps1) correctly isolates the test child and bounds its runtime. The documented broad patterns can exceed the deadline on this machine.

**Confirmed test failure.** [test_workspace.py](tests/test_workspace.py) 3199–3208 expects a sidebar without Hannah Tasks. [default.json](src/voice_harness/workspace_web/panel_catalog/default.json) 67 includes it and the dedicated native Hannah Tasks test passed. The assertion fails before later panel checks execute. Update the intentional expected menu and test each launcher independently so one new item cannot suppress all later checks.

**Intermittent result.** The native Bases edit/layout test timed out waiting for the first a.md button at [line 940](tests/test_workspace.py#L940) in a group. It passed alone. Capture the selected root, index revision and visible loading/error state on timeout. A separate workspace-resume fixture logged JavaScript errors reading stt and map despite passing. Capture unexpected console exceptions as test failures after fixing the fixture or rendering guards. I did not establish a common cause.

Add smaller Windows test groups with explicit runtime dependencies and software rendering for WebEngine. Keep optional device acceptance separate. Run bridge fixtures when integrations change and build the Android projects when their code changes. Keep the launcher isolation test independent of inherited package paths. Lock and verify the actual runtime dependency sets too. The installation paths in [setup-monitor.ps1](scripts/setup-monitor.ps1) 37–59 and [bases-runtime.ps1](scripts/bases-runtime.ps1) 28 use ranges independently of the CI lock.

## Recommended architecture and migration

The [existing implementation review](docs/harness/review.md) is a reasonable description of the call and individual worker behavior. Its headless and resource conclusions need qualification for Monitor-owned jobs, cross-process writes and simultaneous work across nodes. I would keep a single authority for each workflow and make the following boundaries explicit.

| Boundary | Owns | Evidence of successful replacement |
|---|---|---|
| Operator clients | Input, draft, native selection, presentation, explicit confirmation | A second client can reconnect and identify the same operation. A stale command cannot mutate a new one. |
| Application commands | Validation of caller, expected revision, scope and idempotency key, immediate receipt | Desktop and phone receive the same decision for the same intent. Recovery reads the receipt without starting work. |
| Workflow orchestrator | Turn or task sequence, acceptance of delayed results, route constraints and continuation | A fake provider or delayed worker can be substituted without changing the UI or scheduler. |
| Harness | Durable owner and attempt, admission, scoped grants, cancellation, terminal state and resource reservations | No double claims after concurrent starts. A disconnected worker stays visible as unconfirmed until reconciled. |
| Node adapters | Discovery, transport, progress cursor, retry of safe operations, mapping host jobs to remote tickets | A worker can be replaced without editing task, call or UI logic. An unavailable pinned destination never sends input elsewhere. |
| Execution node | Final capacity check, isolated capability, supervision, bounded streams and terminal receipt | Cold and warm starts, resource denial, cancellation and cleanup failure are independently observable per device. |

**Sequence the changes in small releases.**

1. **Protect effects.** Implement fixes 01–06 first, including stale command tests and migrations for pending records. Add the failing workspace assertion to a Windows gate. Do not silently dispatch old Boolean run requests after migration.
2. **Make ownership observable.** Record parent and child IDs, selected node, resource estimate, time queued, measured footprint, cancellation acknowledgement and terminal outcome. Keep transcript text, audio, prompts, keys and private file contents out of diagnostics. Establish a baseline with one host and two synthetic workers.
3. **Separate policy from adapters.** Extract OCR conversion, the task command layer and typed operation results. Give long jobs a reconnectable owner. Keep the existing desktop, phone, SSH and Tailnet transports where they already fit.
4. **Increase concurrency after accounting works.** Measure a cold call, warm call and interrupted call while a remote report and a local index run. Compare p50 and p95 time to first audio, foreground admission wait, queue age, peak RAM/VRAM, Stop acknowledgement and worker release. Set acceptable thresholds from an installed baseline. Preserve the voice reserve at both host and worker.
5. **Keep the review current.** Make the graph policy, client contract fixtures, data retention tests and selected native suites part of CI. Record consequential ownership changes in new ADRs. A cluster-wide scheduler or a service per Python module would add substantial operational cost at this scale.

<a id="verification"></a>
## Verification

### Repository coverage

I inventoried the 508 tracked files and used the repository's Code Graph implementation on the exact commit. The source inventory included 174 Python files, 54 non-vendor JS files and one TypeScript file under src, 13 Android Java files including the fixture, the two Kindroid Apps and alarm bridge, launch/setup scripts, CI, tests and decision records. The review traced high-impact paths across these areas and used targeted manual inspection outside the Python graph. It was not a line-by-line audit of every file, dependency, generated asset or vendored library.

The graph and API observations describe code in this checkout. Network permissions, installed runtime ACLs, device performance and remote machine configuration were not inferred from them. I did not inspect real credential files, private conversations, recordings or models. No external provider sends, live worker requests or CodeRabbit reviews were performed.

### Offline results

**472 distinct Python unittest cases across all 38 test modules.** After deduplicating by fully qualified case name and taking the latest completed result, **459 passed, 12 skipped and 1 failed**. This is a composite of isolated batches. The earlier Bases timeout remains a reliability signal. The green runs do not establish native or live acceptance.

| Check | Result and caveats |
|---|---|
| Code Graph | Initial targeted test_code_graph.py run passed 8 tests. Graph check exited successfully with the OCR cycle described above. |
| Broad offline fixtures | Used scripts/test.ps1 with the shared Windows speech bundle, redirected output and at most 60 seconds per child. The first a–m batch exceeded 60 seconds and lacked Bases packages. Split by module group and supplied the shared Bases, phone and WebRTC dependency paths. The launcher isolation case failed with inherited regex available and passed with a clean PYTHONPATH. |
| Native Monitor and Codex | The initial WebEngine batch logged GPU context loss and timed out. Ran the 53 workspace cases in five bounded groups with software rendering. The Monitor interpreter alone lacked requests for Codex tests. Added the shared speech packages after the Monitor packages for these checks. All 43 Codex cases completed with two platform skips. See finding 21 for workspace failures. |
| Skips | Eight installed-model or OCR checks, two symlink checks, one POSIX permission test and one time-zone-data test. No Android build, emulator, Android instrumentation or physical device run. |
| Additional characterization | Three temporary synthetic probes confirmed findings 01, 02 and 07. A fourth measured finding 16. These probes asserted the observed behavior and are excluded from the suite totals. Temporary test selectors and probes were removed. |

### Reproduction notes for maintainers

* **Task authority** — With a temporary TaskStore, set project P and repository A. Add a report with automatic work disabled, request Run, edit its kind to feature, set repository B under P and inspect TaskRunner.next_task without executing the worker. The selected attempt is patch against B.
* **Delivery ownership** — In the synthetic session fixture, create two uncertain voice turns with the same destination label and allow unresolved claims. Read controls, acknowledge once, read again and repeat the same command. The displayed review text is identical after the first command and both claims disappear.
* **Worker shutdown** — In the node fixture, hold model execution on an event with a bounded fallback, reserve and submit a synthetic warm request, wait for entry and close the worker. Inspect the receipt before releasing the event. It still reports running.
* **Recent-jobs cost** — Populate a fresh State database with completed rows and a short JSON capability field. Time 11 reads of the default 50-row page at each size and inspect the SQLite query plan. Compare before and after indexing under the same runtime.

### Separate installed acceptance

Use synthetic material for Windows device checks and private worker acceptance. Exercise a closed Monitor, two clients, peer loss before and after reservation, an unavailable GPU and an interrupted Office job. Verify the phone and alarm apps across reconnect, process restart, Android permission changes and offline alarm delivery. Confirm that public bridge routes cannot reach operator actions. Live Kindroid acceptance remains separate and requires Marc's explicit approval and a disposable conversation under the repository guide.
