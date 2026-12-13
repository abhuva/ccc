# Voice Harness test suite review

Reviewed commit `6ebbdd52395d606a1a48dc4ab026b029b612306a` on Windows. Companion to [the repository review](CODE_REVIEW.md). The design standard is the [headless harness](docs/harness/README.md), including operator control, private nodes, durable effects and independent clients.

## Decision

**Keep the behavioral breadth. Remove repeated setup, isolate the expensive boundaries, and move policy checks into headless tests.** I found two small consolidations worth making and no evidence for a large deletion. The most useful speed improvement saved about ten seconds in one 21-test module while keeping every case. The largest reliability improvement would be making failures and omissions visible.

| What I measured | Result | What it means |
|---|---|---|
| Offline suite | **472 cases in 38 Python modules. 459 passed, 12 skipped, 1 failed.** | The same sidebar assertion failed again. One passing group also reported JavaScript exceptions. |
| Python coverage in `src/voice_harness` | **21,210 / 25,983 statements (81.6%)**, **6,043 / 8,788 branch exits (68.8%)** | Includes setup, imports and partial runs. It cannot certify browser, child process, Android or device behavior. |
| Potential overlap | 106 passing cases ran measured code but contributed no line or branch exit exclusive to that case | Removing all 106 from the recorded contexts loses **26 lines and 20 branch exits**, even before considering their assertions. |
| Same-module overlap | 53 pairs shared at least 95% of their combined measured points. 30 were in `test_window.py`. | Shared startup dominates some comparisons. The only three exactly matching nonempty pairs came from three audio methods. Different faults failed different methods. |
| CI selection | 9 modules, **144 of 472** case IDs per OS before skips (30.5%) | The Windows and Ubuntu jobs repeat this selection. 328 IDs are outside that workflow. |
| Time | Workspace and Codex accounted for **117.8 of 220.6 seconds** summed across instrumented cases | Start with these fixtures and the node server. These times include per-case setup and teardown under tracing. |

**Recommended order**

1. Repair the failing native test, reject empty selections and distinguish browser errors from a valid negative result. Publish executed and skipped case IDs by runtime.
2. Shorten fixture shutdown, centralize browser helpers and stop creating network services in tests of pure policy. Run the existing session and task contracts on pull requests.
3. Add the first five [regression cases](#regressions) before simplifying old UI coverage. They protect permission, destination, delivery and ownership.
4. Adopt the [two measured consolidations](#consolidations) if the named subtests suit the team. That changes 472 methods to **470** with the same scenarios, before any new tests or splits. Retire legacy UI checks only after deciding what is supported and migrating the behavior they alone cover.

The working tree deliverable is this report. I left the product, tests and workflow unchanged. All experiments below used temporary selectors or process-local substitutions.

## Findings in priority order

### 1 · High · A single failing menu check hides multiple independent regressions

[Workspace test, lines 3080–3243](tests/test_workspace.py#L3080) stops at [the list assertion](tests/test_workspace.py#L3199). The expected list skips Hannah Tasks between Tasks and Task Settings. [The catalog](src/voice_harness/workspace_web/panel_catalog/default.json#L67) includes it. This failed in the earlier review and the new instrumented run. The later panel-opening loop, second Codex panel, safe Markdown rendering, theme persistence and color checks never run in that method.

* Keep one explicit, reviewed expectation for product-facing ordering if order is a requirement. Include Hannah Tasks. Comparing a catalog to itself would let accidental removal pass.
* Give panel opening its own test. Use a named subtest per launcher with a known starting layout and an assertion about the opened view. Isolate multiple-instance behavior and theme persistence. Move the Markdown cases to a renderer fixture with one native integration check.
* Verify the fix by deliberately changing one expected label in a temporary run. Only the ordering check should fail and the later outcomes must still be reported.

This is a recurring design issue. **49 methods span at least 50 lines, 14 span at least 100.** The 14 occupy 2,643 of 13,606 method-span lines. [The Codex approval test](tests/test_codex.py#L1280) spans 349 lines with 82 assertion references. [Tile navigation](tests/test_workspace.py#L2535) spans 283, [Bases editing](tests/test_workspace.py#L855) 267, [workspace resume](tests/test_workspace.py#L3246) 246. Split where a new independent outcome begins. Keep a sequential test when the order itself is the contract, such as a crash after a durable write.

### 2 · High · Browser tests can pass when evaluation fails

[run_javascript](tests/test_workspace.py#L46) returns `None` after two seconds without a callback. [The provider plain-text check](tests/test_workspace.py#L358) accepts any false-like value at line 359, including `None`. The preceding text check is useful, but a missing second result still satisfies the assertion about forbidden elements. There are 13 uses of `assertFalse(javascript(...))` in this file. The passing group containing [workspace resume](tests/test_workspace.py#L3246) again logged JavaScript errors reading `stt` and `map`. Their cause is unresolved.

* Use a distinct timeout sentinel. Require the callback and validate the returned type. For a boolean expression require `assertIs(result, False)`. For the provider case return both exact text and forbidden element count from a single evaluation of an existing bubble.
* Capture unexpected page errors and unhandled rejections, tagged by navigation and test. Fail on those errors after cleaning up the fixture. Avoid treating every Chromium diagnostic as a product error.
* Exercise the helper with a callback that never arrives, an exception, a missing target and a legitimate `false`. Only the last should satisfy a negative boolean assertion.
* The [Bases wait](tests/test_workspace.py#L940) timed out in an earlier grouped run, passed alone and passed again here. On timeout report the requested root alias, revision, loading/error state and visible row count. The evidence does not identify a cause or justify increasing every wait.

### 3 · High · A successful command can verify nothing

I ran [scripts/test.ps1](scripts/test.ps1#L25) with an intentionally unmatched pattern. It printed `Ran 0 tests`, `NO TESTS RAN` and returned **exit code 0**. Its bootstrap relies on `wasSuccessful()` alone. The coverage run needed 19 bounded selections. A misspelled selector, omitted group or optional runtime can leave a deceptively green summary.

* Fail when a required selection discovers zero cases, when an expected module is absent or when every case in a required group skips. Preserve explicit optional groups and record their reasons. Test the runner itself with empty, all-skipped, failing, passing and timed-out synthetic children.
* [Workspace](tests/test_workspace.py#L177) has 25 program-argument guards. [Window](tests/test_window.py#L36) and [Monitor](tests/test_monitor.py#L51) can create `QApplication([])` first. Reusing that instance can skip native assertions. A broad `ImportError` around the workspace window import can also hide a broken dependency. Require the real import and a named application in a dedicated WebEngine job.
* [Launcher child setup](tests/test_monitor_launcher.py#L38) inherits the whole parent environment. [The missing-regex test](tests/test_monitor_launcher.py#L151) previously failed when the parent supplied the package and passed with a clean `PYTHONPATH`. Clear inherited Python search paths for this fixture and disable user site packages. Test that the result stays the same with a deliberately populated parent path.
* Keep the 60-second hard limit and redirected output. Divide by runtime and explicit module or case list, verify the union against discovery and reject accidental duplicates. A timeout is a failed group even when some cases printed `ok`.

### 4 · High · The CI gate misses whole workflows and changes to their inputs

[contracts.yml](.github/workflows/contracts.yml#L3) runs the nine rows marked **CI** below. It watches source and tests but omits `integrations/**`, `scripts/**` and `android/**`. A bridge-only change can miss the workflow that invokes its existing tests. The desktop, phone, shared session and task suites can regress independently of the selected contracts.

| Proposed group | Required evidence |
|---|---|
| Portable contracts on each change | Keep the current nine. Add dependency-compatible state, settings, session, task and Code Graph cases. Run the architecture check separately on the current commit. Split platform imports out of pure contracts when needed. |
| Windows speech and transport | Phone, call audio, speaker, provider, residency, decisions, Monitor IPC and launcher. Run launcher with a clean child environment. Use synthetic connectors and loopback only. |
| Windows Monitor | Codex protocol and service separately from native panels. Use bounded WebEngine groups with the Monitor interpreter, software rendering, explicit dependency checks and page-error capture. |
| Bridge and mobile | Trigger on bridge code, integration assets and Android sources. Provision Node explicitly. [Hannah Tasks](tests/test_hannah_tasks.py#L25) can skip without Node while [Alarms](tests/test_hannah_alarms.py#L113) invokes it directly. Build mobile clients and add a disposable emulator job for [AlarmFixture](android/alarms/src/androidTest/java/com/voiceharness/alarms/AlarmFixture.java). |
| Installed acceptance | Track Windows model, GPU, OCR, actual device and two-machine acceptance separately. Report unavailable capabilities as unverified. Keep live provider traffic outside automated review. |

Use the same checked-in group definitions for local and CI selection. Give each required group an owner, dependency set and skip policy. Publish counts and durations per case. A second OS adds useful platform coverage without increasing the number of selected case IDs.

### 5 · High · The tests exercise different versions of the operator contract

[FixtureMonitor.dispatch](tests/test_workspace.py#L79) handles a few commands and otherwise returns a snapshot. A misspelled or newly added command can look successful. Several views inject dictionaries directly. The real [operator dispatch](src/voice_harness/monitor_operator.py#L59) had **65 unexecuted statements and 58 missing branch exits** within its definition in the measured interpreter. [The headless entry-point test](tests/test_monitor.py#L251) also runs a child outside that measurement.

Use a strict fake that rejects unexpected commands, records the payload and returns the right response shape. Run a small shared table against the real dispatcher and application with fake capability adapters. Check accepted and stale job IDs, malformed fields, duplicate delivery actions, changed routes and the resulting durable state. Retain a thin native test for the UI's serialization, accessibility and display. A client seeing an updated snapshot alone cannot establish that the intended command ran.

[Task tests](tests/test_tasks.py#L21) have a related boundary problem. The test named [model output cannot change worker authority](tests/test_tasks.py#L313) returns a regular plan containing a report and a fix. It checks that planning stops with automatic work disabled. Its fake prepares work itself, bypassing [the production worker selection](src/voice_harness/task_workers.py#L60). Rename that case to describe its actual promise. Add a separate case using production preparation with synthetic adapters, unexpected authority fields and a changed task after approval. Verify the selected capability, destination and cloud grant before execution.

### 6 · Medium · Expensive setup is repeated for unrelated assertions

[NodeTests.setUp](tests/test_node_placement.py#L80) starts a worker and a loopback HTTP server per method. Even [the failed discovery future case](tests/test_node_placement.py#L448) operates on a separate placement object. Server shutdown can wait for the serving loop to wake up.

| Isolated node run without tracing | Result | unittest elapsed |
|---|---|---:|
| Original fixture | 21 passed | 14.249 s |
| Default test server polling interval changed to 10 ms in the child | 21 passed | 3.781 s |

This single paired observation saved **10.468 s (73.5%)**. It is an estimate, with possible order and machine-load effects. The experiment changed the default for `ThreadingHTTPServer.serve_forever` within the test process. For adoption pass `kwargs={"poll_interval": 0.01}` to the relevant test server threads, as [completion](tests/test_completion.py#L94) already does with 20 ms. Repeat in alternating order and check shutdown and leaked threads. Leave production timing alone.

Create a base fixture for placement data, then opt into the worker and finally HTTP where required. Keep real loopback for caller identity, lost responses and stop propagation. Avoid sharing one mutable worker across tests. Similarly, [workspace setup](tests/test_workspace.py#L98) starts both IPC and HTTP. Document store, image, layout and catalog contracts can use temporary directories directly.

### 7 · Medium · Similar Qt startup paths obscure distinct settings behavior

The memory, residency and backend tests at [326](tests/test_window.py#L326), [589](tests/test_window.py#L589) and [608](tests/test_window.py#L608) share over 99% of measured points pairwise. The assertions cover different settings, idle policy, persisted values, invalid combinations and the next job's profile. Put the variations in named headless cases using [ApplicationTests](tests/test_application.py#L22). Preserve the transition from one choice to another where it matters. Keep one click-through check for each supported UI path.

I found construction of `voice_harness.window.Window` in tests and no production construction in the reviewed tree. [The main entry point](src/voice_harness/__main__.py) opens the workspace, and [ClassicMonitor](scripts/start.ps1) selects `monitor_app`. Check external use before retiring any of the **27** legacy cases. They include distinct Hermes, playback and cloning behaviors. They cost only 4.2 traced seconds collectively.

* [Lines 521–549](tests/test_window.py#L521) repeat much of [application call admission](tests/test_application.py#L176). Keep blocked controls, operation label and re-enablement in the UI. Keep the durable gate, phone exception and duplicate-call result at the application boundary. Remove the immediate recheck at 549 after the same predicate succeeded at 548.
* [Lines 551–562](tests/test_window.py#L551) call the application directly and inspect saved output and call arguments. Move those checks to the headless fixture with an explicit finished event. Preserve the receiver-disconnect scenario separately.
* [Code Graph line 90](tests/test_code_graph.py#L90) calls the same query twice and compares the answers. This checks repeatability but two identically wrong responses pass. Assert an independent node/edge expectation, then compare against a reopened index if persistence is the point. Keep the committed site and incomplete-coverage assertions.

<a id="consolidations"></a>
## What can be consolidated safely

### Compare failure detection before counting tests

The three methods at [354](tests/test_barge_audio.py#L354), [433](tests/test_barge_audio.py#L433) and [464](tests/test_barge_audio.py#L464) each reached exactly the same **438** executable line and branch-exit points. All passed unchanged. I substituted two faults in [SpeechFinish](src/voice_harness/dictation.py#L42) in separate test children.

| Temporary fault | Constant noise and configurable finish | Buffered speech across deadline | Follow-up after grace |
|---|---|---|---|
| Force the finish window to four seconds | **Failed** the three-second row, 720 reads vs 630 maximum | Passed | Passed |
| Set grace to zero | Passed | Passed | **Failed** with just the opening words |

These experiments establish distinct detection for two cases. They do not prove the third is disposable. Its single delayed result without the extra burst is a different timing condition. Keep all input schedules and expected transcripts. Keep [the threaded pending-recognition test](tests/test_barge_audio.py#L495) separate because it exercises real coordination.

**Candidate A · Replace the two delayed decoder methods with one named matrix.** The 61-line region at 433–493 can be expressed in 41 lines. The trial below passed both schedules, checked the expected releases and empty queue, and covered the exact same **401 raw source transitions** as the original pair in separate targeted runs. Both took 0.205 s under tracing. This is a maintenance saving. Raw transitions include function entry and exit, and are a different measure from the 438 points above. The matrix still uses a private decoder argument position. A later fixture improvement could expose a named boundary for the frame position.

<details>
<summary>Trial replacement inside BargeAudioTests using the existing imports</summary>

```python
    def test_delayed_decode_preserves_follow_up(self):
        cases = [
            ("buffered", {450: 500},
             [4000]*5 + [0]*40 + [5000]*4 + [0]*60,
             {4000: "Starting our call", 5000: "I am still speaking"},
             "Starting our call I am still speaking", 890, 910),
            ("after grace", {500: 510, 520: 560},
             [4000]*5 + [0]*36 + [350] + [0]*10 + [5000]*4 + [0]*4 + [6000]*4 + [0]*60,
             {4000: "Starting our call", 5000: "still speaking", 6000: "and this too"},
             "Starting our call still speaking and this too", 1040, 1070),
        ]
        for label, delays, levels, phrases, expected, low, high in cases:
            with self.subTest(scenario=label):
                pending, released = {}, []

                class Delayed(ImmediateDecoder):
                    def submit(self, op, *args):
                        if op.__name__ == "decode" and args[-2] in delays:
                            future = Future()
                            pending[delays[args[-2]]] = (future, op, args)
                            return future
                        return super().submit(op, *args)

                def release(index):
                    if index in delays.values():
                        self.assertIn(index, pending)
                        future, op, args = pending.pop(index)
                        future.set_result(op(*args))
                        released.append(index)

                mic, device = self.finish_input(levels, release)
                recognizer = SimpleNamespace(transcribe=lambda pcm: phrases.get(int(pcm.max()), ""))
                with patch("voice_harness.dictation.ThreadPoolExecutor", Delayed):
                    text = capture_turn(mic, lambda *_: nullcontext(recognizer),
                                        CallInput(chunk=0.3, paragraph=10.0), Event(), Mock(), Mock(),
                                        capture_started=Mock(), speech_started=Mock(),
                                        reply_pending=lambda: False, hands_free=True)
                self.assertEqual(released, list(delays.values()))
                self.assertFalse(pending)
                self.assertEqual(text, expected)
                self.assertTrue(low <= device.read.call_count <= high, device.read.call_count)
```

</details>

**Candidate B · Fold the two mean edge cases into the existing scalar formula matrix.** Append `("[1e308, 1e308].mean()", 1e308)` and `('["irrelevant"].mean()', None)` to [the table ending at line 606](tests/test_bases.py#L576). Keep its two batches and [expression-level assertions](tests/test_bases.py#L563). Remove [the separate method](tests/test_bases.py#L1105) only with those rows retained.

I tried appending both expressions to the second batch. The two original methods and the proposed combined method passed. The pair reached 1,439 raw source transitions and the combined version 1,422. All 17 lost transitions were fixture processing in `bases_tags.py` (10), `bases_index.py` (4) and `bases_yaml.py` (3). The existing [cell suggestions test](tests/test_bases.py#L306) alone already traversed all 17, as did several backlink tests. The tradeoff is losing independent execution of the mean case on a body-only document. Keep it separate if that combination is intentional. Check the full Bases group after the change.

### Other overlap to remove or retain

| Evidence | Decision |
|---|---|
| 23 nested `javascript` definitions and 25 `wait_for` definitions across the Python suite. One identical syntax tree for `javascript` occurs 16 times. Two `wait_for` versions occur 10 and 7 times. | Consolidate helper implementations with explicit page, timeout and diagnostic arguments. Share [workspace](tests/test_workspace.py#L197) and [Codex](tests/test_codex.py#L1684) behavior. Allow page replacement on reload. |
| [Call send failure](tests/test_call.py#L247) and the interrupted-draft case share 98.4% of points. | Keep both. One must survive reopening storage. The other must hold a new draft while the earlier delivery remains uncertain. |
| [State single owner](tests/test_state.py#L20) and [queued work single owner](tests/test_harness_contract.py#L107) both use events and a pool. | Keep both. One covers the foreground slot, the other capability matching and durable background cancellation. Share only synchronization helpers. |
| [Task inbox races](tests/test_tasks.py#L121) and [rotation recovery](tests/test_tasks.py#L157) use similar files. | Keep separate crash points. Parameterize the common fixture and compare captured IDs, preserved new bytes and published document count. |
| [Process sampling](tests/test_process_monitor.py) has a pair with 95.1% overlap. | Group ownership and PID reuse assert different behavior. Keep the two checks and the injected clock. |
| [Prefill](tests/test_speaker.py#L48) and [refill](tests/test_speaker.py#L87) both assert no playback within 100 ms. | Preserve both states. Add a barrier proving that the consumer reached the buffer decision and inspect the state there. A delayed thread can otherwise satisfy the negative wait. Keep a bounded threaded integration case. |
| [Idle-turn call fixture](tests/test_call.py#L289) took 9.35 traced seconds. Its frame source repeatedly waits 1 ms. | Test phrase boundaries with a controlled frame source and explicit completion signals. Keep one real threaded handoff and compare exact sends, preserved tail and delivery gate. Shortening all timeouts would make slow machines less reliable. |

<a id="regressions"></a>
## Regression cases that would improve coverage

Use isolated temporary state, synthetic data and fake edges. Run the actual application, orchestration, claim and persistence code. Treat these as proposed expectations. The earlier review reproduced the underlying behaviors of 01, 02 and 07 with probes. I have not run every proposed case against the current tree.

| Priority and original finding | Extend this fixture | Arrange, act and assert |
|---|---|---|
| **1** · [01 task authorization](CODE_REVIEW.md#01) | [Task runner](tests/test_tasks.py#L313) | Disable automatic work. Queue Run for a report in repository A. Change it to a feature or change the repository to B before claim. Require fresh approval, zero patch starts and no new cloud grant. Retain the unchanged approval as a positive control. |
| **2** · [02 delivery review](CODE_REVIEW.md#02) | [Headless application](tests/test_application.py#L176) plus [multiple claims](tests/test_harness_contract.py#L63) | Create two unresolved turns with the same label. Have two clients review A. Acknowledge A twice, reopen state and verify B remains, exactly one receipt changed and no send occurred. Also check a stale or unknown ID. |
| **3** · [03 stale destination](CODE_REVIEW.md#03) | [Sessions](tests/test_sessions.py#L276) and operator dispatch | Render a local session, then switch to cloud or change an endpoint under the same name. Try text and Call with the old view. Require no provider call, microphone open, turn or claim. Verify the draft survives and a fresh choice works. |
| **4** · [04 lost acceptance](CODE_REVIEW.md#04) | [Phone receipt](tests/test_sessions.py#L247) plus desktop IPC | Lose the response after commit. Complete and restart. Recover the same submission with one persisted turn and one synthetic provider call. Changed login or payload must neither duplicate nor disclose the first receipt. |
| **5** · [05 private worker ownership](CODE_REVIEW.md#05) | [Office review](tests/test_review.py#L100) and [node caller test](tests/test_node_placement.py#L179) | Use two enrolled synthetic callers. B cannot inspect, replace or cancel A's job, including after restart. A can still recover it. Exact job ID and caller ownership are separate properties. |
| **Next** · [06 cloud accounting](CODE_REVIEW.md#06) | [Restricted Codex worker](tests/test_codex.py#L481) | Compare Office report and authorized patch requests. Verify declared cloud use, admission under exhausted budget and the actual adapter invoked. A denied job cannot reach the adapter. |
| **Next** · [07 shutdown](CODE_REVIEW.md#07) and [08 remote cancellation](CODE_REVIEW.md#08) | [Running cancellation](tests/test_node_placement.py#L581) and [lost replies](tests/test_node_placement.py#L234) | Gate execution on an event. Close during reserved and running states, then lose the cancel reply. Keep remote identity and show an unconfirmed state until a terminal receipt. Release in cleanup. Count executions and ignore late output. |
| **Next** · [09 discovery](CODE_REVIEW.md#09) and [10 scheduling](CODE_REVIEW.md#10) | [Failed future](tests/test_node_placement.py#L448) and [priority](tests/test_harness_contract.py#L287) | Advance an injected clock past freshness while a probe is still pending. Hold node A, let compatible node B proceed and verify interactive headroom and per-node limits. Reject duplicate claims. |
| **Next** · [11 memory parity](CODE_REVIEW.md#11) | [Automatic local completion](tests/test_completion.py#L180) | Same physical target under Automatic and pinned-local routing. Compare cold, warm and model switch under a competing allocation. Require the same incremental reservation exactly once, including a typed-turn control. |
| **Next** · [12 provider cooldown](CODE_REVIEW.md#12) | [In-memory send](tests/test_call.py#L260) and [history pacing](tests/test_provider.py#L28) | Two sequential hosts share a temporary bundle. Issue synthetic 429 responses with numeric and date-form deadlines. Restart before expiry. Require zero further POSTs until a new explicit send after expiry. Keep history pacing independent. |
| **Next** · [13 Monitor lifetime](CODE_REVIEW.md#13) and [14 client parity](CODE_REVIEW.md#14) | [OCR](tests/test_workspace_ocr.py#L66), [Supernote](tests/test_supernote.py#L240), [Monitor](tests/test_monitor.py#L165) | Close the submitting UI during work, attach a second client, recover by job ID and verify one terminal outcome. Pin intended behavior for truly client-owned activity separately. |
| **Next** · [15 durable evidence](CODE_REVIEW.md#15) | [Codex terminal save](tests/test_codex.py#L525) | Emit progress longer than the display budget followed by a short failed verification. Reconnect and reopen. Require the final failure and provenance in the stored result and downstream input. |
| **Follow-up** · [16–17 scaling](CODE_REVIEW.md#16) | State, task and monitor fixtures | Compare small and large synthetic histories. Check returned page bounds, query plan, rows read and writes per progress burst. Keep elapsed trends in a benchmark outside timing-sensitive assertions. |
| **Follow-up** · [18–19 privacy and recovery](CODE_REVIEW.md#18) | [Scope](tests/test_workspace_ocr.py#L135), [provider errors](tests/test_state.py#L60), persisted sessions | Seed synthetic private markers and one damaged record. Check public responses, diagnostics and sibling records after restart. Preserve the damaged record for operator recovery. Exercise link handling on a capable runner. |
| **Follow-up** · [20 architecture](CODE_REVIEW.md#20) | [Graph rules](tests/test_code_graph.py#L78) | Cover an allowed adapter import, forbidden direct and transitive UI dependency, unresolved module and real graph gate. Require a clear result for incomplete coverage. |

### Where the Python gaps are concentrated

The following counts are measured in the parent interpreter. Unexecuted branches can reflect missing paths, out-of-process execution or optional devices. They are useful for choosing where to inspect the assertions.

| Production file | Statements hit | Branch exits hit | Focus |
|---|---:|---:|---|
| [monitor_operator.py](src/voice_harness/monitor_operator.py#L59) | 33/107 | 8/68 | Real command dispatch and stale operations |
| [task_workers.py](src/voice_harness/task_workers.py#L60) | 164/255 | 41/90 | Production preparation, work selection and grants |
| [node_worker.py](src/voice_harness/node_worker.py#L526) | 490/693 | 118/220 | Cold recheck, expiry and execution failure. The total includes startup and real model paths. |
| [node_adapters.py](src/voice_harness/node_adapters.py#L23) | 117/146 | 29/54 | Remote handoff, retry and cancellation outcomes |
| [review_server.py](src/voice_harness/review_server.py) | 157/211 | 33/54 | Caller ownership across restart |
| [placement.py](src/voice_harness/placement.py#L372) | 306/366 | 106/158 | Stale and incompatible offers |
| [application.py](src/voice_harness/application.py#L270) | 692/828 | 204/274 | Route edits, stale destination and operator commands |
| [session_store.py](src/voice_harness/session_store.py) | 267/287 | 57/68 | Receipt ownership and configuration revision despite high coverage |
| [harness.py](src/voice_harness/harness.py#L137) | 391/419 | 101/132 | Reservation parity, yield and re-admission |
| [call.py](src/voice_harness/call.py) | 121/130 | 38/42 | Keep the call order tests. Add cross-client recovery at the application layer. |

## Inventory and disposition

**Shared** counts passing cases that reached measured code but had no exclusive executable line or branch exit among passing cases. A zero can also mean the module was skipped or ran elsewhere. Time is summed instrumented case time rounded to tenths of a second. **CI** means selected by the current contracts workflow. Click a module to inspect the fixture.

| Test module | Cases | Shared | Seconds | Recommendation |
|---|---:|---:|---:|---|
| [application](tests/test_application.py) **CI** | 7 | 2 | 0.8 | Grow the headless operator contract. Keep matching disconnect and snapshot consistency. |
| [barge_audio](tests/test_barge_audio.py) | 23 | 14 | 0.9 | Combine delayed decoder setup. Preserve timing, loss, echo and phone distinctions. |
| [bases](tests/test_bases.py) **CI** | 45 | 12 | 8.0 | Fold mean rows into formulas. Keep differential filter, conflict, watcher and partial-write cases. |
| [call](tests/test_call.py) **CI** | 14 | 6 | 12.5 | Control the idle-turn clock. Preserve send ordering and interruption points. |
| [cloning](tests/test_cloning.py) | 4 | 0 | 0.1 | Keep collision, invalid input and atomic failure coverage. |
| [code_graph](tests/test_code_graph.py) | 8 | 0 | 2.3 | Strengthen independent expected graph checks. Include in CI. |
| [codex](tests/test_codex.py) | 43 | 7 | 37.2 | Separate protocol, service, worktree and browser groups. Keep cancellation and terminal-save failures. |
| [completion](tests/test_completion.py) **CI** | 21 | 3 | 3.4 | Keep named validation rows. Add pinned-local parity. Start the server only for transport cases. |
| [decisions](tests/test_decisions.py) | 11 | 3 | 9.1 | Preserve queued vs running stop and RAM vs VRAM. Prefer event gates over timing margins. |
| [fluid_vulkan](tests/test_fluid_vulkan.py) | 6 | 1 | <0.1 | Keep synthetic protocol, false GPU readiness and malformed timing separate from installed smoke. |
| [hannah_alarms](tests/test_hannah_alarms.py) **CI** | 4 | 0 | 0.2 | Keep all four. Instrument the bridge separately and pair with emulator acceptance. |
| [hannah_tasks](tests/test_hannah_tasks.py) **CI** | 8 | 1 | 0.3 | Keep separate owner, private remote and partial-client cases. Require Node in the bridge job. |
| [harness_contract](tests/test_harness_contract.py) **CI** | 17 | 4 | 0.9 | Preserve migration, ownership, resource priority, delayed results and lineage. High value per second. |
| [jevos_vulkan](tests/test_jevos_vulkan.py) | 2 | 0 | <0.1 | Keep probability semantics and optional backend agreement. |
| [lfm3_playground](tests/test_lfm3_playground.py) | 7 | 1 | 4.0 | Move budget, history and tag rules below Qt. Keep one settings and streaming interaction. |
| [llm](tests/test_llm.py) | 4 | 0 | <0.1 | Keep host-bound keys, stream limits and incomplete-history checks. |
| [local_models](tests/test_local_models.py) | 4 | 0 | <0.1 | All skipped. Keep as an explicit installed group. |
| [model_residency](tests/test_model_residency.py) | 8 | 2 | 0.3 | Keep claimed-model expiry, eviction and backend replacement separate. |
| [monitor](tests/test_monitor.py) | 11 | 1 | 8.2 | Keep real child launch and reconnect. Split unrelated entry-point actions and capture child coverage. |
| [monitor_launcher](tests/test_monitor_launcher.py) | 7 | 0 | 7.5 | Sanitize the child environment. Preserve missing vs interrupted setup fixtures. |
| [music_player](tests/test_music_player.py) | 5 | 0 | 0.5 | Keep detached lifetime and delayed callback invalidation. Verify output in installed acceptance. |
| [node_placement](tests/test_node_placement.py) **CI** | 21 | 4 | 13.7 | Make HTTP optional, shorten polling and add shutdown reconciliation. |
| [office](tests/test_office.py) | 1 | 0 | 1.1 | Label the loopback JevOS compatibility path. Confirm supported callers before retiring it. |
| [phone](tests/test_phone.py) | 17 | 4 | 6.2 | Keep real loopback and WebRTC coverage. Add identity change during receipt recovery. |
| [pocket_cuda](tests/test_pocket_cuda.py) | 3 | 0 | <0.1 | Keep cache key and missing-runtime checks. Verify cancellation recovery on GPU separately. |
| [process_monitor](tests/test_process_monitor.py) | 4 | 1 | <0.1 | Keep independent PID reuse and stale-sample checks. |
| [provider](tests/test_provider.py) | 3 | 0 | 0.5 | Keep HTTP/1 single POST, split decoding and history pacing. Add shared send cooldown. |
| [review](tests/test_review.py) **CI** | 7 | 0 | 2.3 | Add two callers to durable receipt coverage. Preserve snapshot confinement. |
| [sessions](tests/test_sessions.py) | 11 | 2 | 1.0 | Promote to CI. Extend existing restart, profile and phone receipt cases across clients. |
| [settings](tests/test_settings.py) | 5 | 2 | <0.1 | Retain separate migration formats and independent section saves. |
| [speaker](tests/test_speaker.py) | 4 | 3 | 0.2 | Keep startup, refill, interruption and drain. Strengthen negative timing assertions. |
| [state](tests/test_state.py) | 3 | 1 | 0.1 | Keep stale-ID, error redaction and single-owner checks. |
| [supernote](tests/test_supernote.py) | 12 | 3 | 3.9 | Preserve parser, authority, interrupted import and cross-client publication. Share transport setup. |
| [tasks](tests/test_tasks.py) | 26 | 7 | 4.4 | Promote to CI. Reuse inbox fixtures and test actual worker authority. |
| [window](tests/test_window.py) | 27 | 8 | 4.2 | Move policy checks first. Review remaining UI-only cases against supported launch paths. |
| [workspace](tests/test_workspace.py) | 53 | 10 | 80.6 | Split native flows by outcome. Share strict browser helpers. Move pure backend checks out of WebEngine setup. |
| [workspace_explorer](tests/test_workspace_explorer.py) | 8 | 4 | 1.3 | Share blocked-scan setup. Keep capacity, stale cache and create-during-scan outcomes. |
| [workspace_ocr](tests/test_workspace_ocr.py) | 8 | 0 | 4.5 | Separate job recovery, path authorization, export rendering and installed OCR. |

## Measurement and limitations

* I ran the 11 state, provider and settings cases first, then the remaining modules. All 472 distinct IDs completed across **19** isolated selections using [scripts/test.ps1](scripts/test.ps1), redirected output, offscreen Qt and at most 60 seconds per child. Workspace used five groups sliced from the sorted method names. The Monitor interpreter handled Codex, Workspace, Supernote and OCR with speech dependencies appended. The speech runtime used shared Bases, phone and WebRTC dependencies as required. Launcher was isolated from inherited paths. This composite offline result covers Windows. I did not run Linux CI.
* Twelve skips comprised eight installed model or OCR cases, two symlink cases, one POSIX mode case and one missing time-zone-data case. The failing workspace method is included in overall execution coverage. Both Node application fixtures ran via Python. No live Kindroid, real model, physical device, private peer or Android acceptance was performed.
* Coverage.py 7.18.0 traced branches for all 174 Python files under `src/voice_harness`. Each child started capture before importing its selected modules. A temporary wrapper switched the context to the fully qualified case ID around `TestCase.run` and cleared it afterward. Combined totals include imports and class setup. Case comparisons exclude the unnamed context, include each case's setup and cleanup, and count a named subtest under its parent. Background work can be attributed to the active case. Instrumentation affects timing. The AST inventory counts direct test methods, including 12 async phone methods, and excludes the nested `test_filter` helper.
* For each case I combined executed, non-excluded statement lines with executed branch exits from the coverage report. Pair similarity is the intersection divided by the union of the two sets, within a module and excluding empty sets. The 53-pair count includes partial executions. The 106-case analysis uses only passing cases. Their collective removal from the recorded data changes **16,429 to 16,403** attributed lines and **5,822 to 5,802** branch exits. This is a set subtraction experiment. It does not predict every effect of physically removing cases or changing their order.
* Twelve passing cases had no attributed in-scope execution. Four cover [the alarm bridge](integrations/kindroid/hannah-alarms/office_bridge.py) or Node, seven cover launcher processes, and one checks detached music service lifetime. The parent recorded zero statements in `__main__.py`, `pocket_cuda_worker.py` and `qt_music_output.py`. The Monitor child demonstrably imports the entry point. Collect child, bridge and browser coverage separately before drawing conclusions about these components.
* The timing comparison, deliberate faults and two consolidation trials used separate test children and are excluded from baseline counts. Temporary selectors were removed. The proposed merges were exercised as isolated substitutions. I did not run a permanently modified suite or establish equivalence for all faults.

### Review rule for future deletions

Require a named surviving assertion for each behavior, including the same failure timing, caller identity, restart boundary and observable side effects. Run the proposed replacement alone and with its neighbors. Compare the union of covered statements and branch exits against the baseline. Explain any moved coverage. Test at least one plausible wrong outcome against each retained contract. Repeat timing-sensitive groups in a different order with fresh state. Reject a simplification that introduces a skip, suppresses failure detail, loses a unique negative check or makes a real adapter reachable only through a fake.

The useful measures after cleanup are time to a trustworthy failure, independent behaviors verified, regressions detected and required cases actually run. Track the number of methods as a maintenance statistic.

## Case index for the overlap review

<details>
<summary>Show all 106 passing cases with measured execution and no exclusive line or branch exit</summary>

Entries link to the original methods in source order. The number in parentheses is the count of distinct executable lines plus branch exits reached by that case. Shared setup can dominate this number. Use the list to locate common fixtures and compare assertions. The audio experiment above shows why deleting on this metric alone is unsafe.

**test_application.py**

- [`test_phone_session_view_identifies_the_latest_saved_reply`](tests/test_application.py#L48) (796)
- [`test_startup_loads_local_session_without_reading_provider_history`](tests/test_application.py#L193) (756)

**test_barge_audio.py**

- [`test_reference_spans_two_render_timestamps_and_expires`](tests/test_barge_audio.py#L29) (29)
- [`test_cleaned_speech_uses_confirmation_and_preserves_onset`](tests/test_barge_audio.py#L39) (114)
- [`test_barge_in_requires_three_seconds_and_keeps_all_speech`](tests/test_barge_audio.py#L103) (138)
- [`test_barge_in_keeps_weak_syllables_and_small_dropouts_during_the_speaking_window`](tests/test_barge_audio.py#L121) (146)
- [`test_only_active_playback_requires_vad_to_confirm_interrupting_speech`](tests/test_barge_audio.py#L140) (120)
- [`test_small_dropout_keeps_the_valid_frame_and_requires_a_clean_finish_pause`](tests/test_barge_audio.py#L210) (135)
- [`test_hands_free_turns_match_through_windows_and_webrtc_capture`](tests/test_barge_audio.py#L244) (580)
- [`test_recognized_words_finish_desktop_dictation_under_constant_noise`](tests/test_barge_audio.py#L354) (438)
- [`test_unrecognized_hum_keeps_an_established_turn_open_in_steady_noise`](tests/test_barge_audio.py#L381) (507)
- [`test_steady_noise_with_hallucinated_words_only_gets_one_brief_grace`](tests/test_barge_audio.py#L396) (505)
- [`test_word_timestamps_keep_the_finish_window_independent_of_loud_tail_noise`](tests/test_barge_audio.py#L412) (453)
- [`test_speech_buffered_after_the_deadline_can_extend_the_desktop_turn`](tests/test_barge_audio.py#L433) (438)
- [`test_follow_up_during_final_check_gets_its_own_finish_pause`](tests/test_barge_audio.py#L464) (438)
- [`test_pending_recognition_can_extend_the_desktop_turn`](tests/test_barge_audio.py#L495) (436)

**test_bases.py**

- [`test_simple_note_filters_skip_unrelated_rows_before_typed_evaluation`](tests/test_bases.py#L147) (1019)
- [`test_cell_edit_preserves_body_unrelated_yaml_and_conflicting_value`](tests/test_bases.py#L286) (260)
- [`test_body_tag_edit_with_preserved_size_and_mtime_updates_saved_query`](tests/test_bases.py#L399) (861)
- [`test_backlinks_list_and_count_include_body_and_yaml_links_in_saved_table`](tests/test_bases.py#L433) (1036)
- [`test_backlinks_resolve_new_targets_and_drop_deleted_sources`](tests/test_bases.py#L471) (919)
- [`test_backlinks_backfill_existing_cache`](tests/test_bases.py#L494) (925)
- [`test_grouped_summaries_cover_the_limited_view_across_pages`](tests/test_bases.py#L516) (721)
- [`test_link_comparison_and_labels_use_resolved_targets`](tests/test_bases.py#L540) (1068)
- [`test_computed_file_field_waits_for_backlink_sources_to_be_indexed`](tests/test_bases.py#L695) (953)
- [`test_existing_attachment_path_backfill_and_qualified_cover`](tests/test_bases.py#L740) (997)
- [`test_reconciliation_reads_edits_with_preserved_size_and_mtime`](tests/test_bases.py#L837) (871)
- [`test_mean_preserves_large_finite_values`](tests/test_bases.py#L1105) (931)

**test_call.py**

- [`test_large_mic_gap_preserves_the_draft_and_sends_it_on_the_same_turn`](tests/test_call.py#L148) (790)
- [`test_failed_send_leaves_one_durable_claim_and_preserves_message`](tests/test_call.py#L247) (441)
- [`test_stop_in_capture_sends_nothing`](tests/test_call.py#L278) (137)
- [`test_cancel_before_reply_has_no_retry_and_marks_delivery_uncertain`](tests/test_call.py#L369) (448)
- [`test_interrupt_playback_cancels_audio_and_reopens_no_device`](tests/test_call.py#L442) (845)
- [`test_interrupted_draft_is_held_if_earlier_delivery_is_uncertain`](tests/test_call.py#L500) (436)

**test_codex.py**

- [`test_summary_deltas_keep_index_order_until_the_completed_item`](tests/test_codex.py#L45) (47)
- [`test_isolated_task_branch_survives_failed_observation_and_legacy_records`](tests/test_codex.py#L586) (1198)
- [`test_remote_isolated_tasks_use_the_registered_repository_on_the_service_host`](tests/test_codex.py#L680) (831)
- [`test_manager_removal_serializes_late_session_registration`](tests/test_codex.py#L850) (967)
- [`test_manager_revalidates_git_registration_before_removing_checkout`](tests/test_codex.py#L907) (930)
- [`test_catalog_route_has_its_own_timeout`](tests/test_codex.py#L1152) (547)
- [`test_idle_panels_stay_stable_during_a_turn_and_stream_reconnect`](tests/test_codex.py#L1631) (1570)

**test_completion.py**

- [`test_completion_can_run_without_qt_application`](tests/test_completion.py#L106) (309)
- [`test_malformed_metadata_keeps_context_from_the_selected_mount`](tests/test_completion.py#L117) (20)
- [`test_gpu_reservation_excludes_another_process_and_releases`](tests/test_completion.py#L437) (12)

**test_decisions.py**

- [`test_disable_cancels_queued_scoring`](tests/test_decisions.py#L106) (387)
- [`test_rotation_and_restart_retain_the_latest_hundred_scores`](tests/test_decisions.py#L150) (158)
- [`test_gpu_ram_status_uses_available_memory_after_headroom`](tests/test_decisions.py#L192) (697)

**test_fluid_vulkan.py**

- [`test_sends_mono_pcm_and_treats_empty_transcript_as_valid`](tests/test_fluid_vulkan.py#L60) (31)

**test_hannah_tasks.py**

- [`test_kindroid_app_uses_the_relay_and_handles_rejected_or_uncertain_requests`](tests/test_hannah_tasks.py#L26) (1)

**test_harness_contract.py**

- [`test_migration_preserves_unresolved_delivery_and_enables_wal`](tests/test_harness_contract.py#L44) (83)
- [`test_restart_requeues_repeatable_jobs_and_keeps_uncertain_effects_interrupted`](tests/test_harness_contract.py#L131) (104)
- [`test_idle_claim_checks_live_ram_even_with_a_large_saved_call_peak`](tests/test_harness_contract.py#L162) (337)
- [`test_listening_call_reserves_cold_recognition_memory`](tests/test_harness_contract.py#L233) (379)

**test_lfm3_playground.py**

- [`test_switches_the_model_for_budget_and_chat_with_fresh_history`](tests/test_lfm3_playground.py#L106) (632)

**test_model_residency.py**

- [`test_recognition_expiry_uses_last_utterance_and_cannot_evict_a_claimed_model`](tests/test_model_residency.py#L67) (141)
- [`test_resident_call_loads_before_listening_and_reuses_recognizer_after_stop`](tests/test_model_residency.py#L218) (579)

**test_monitor.py**

- [`test_terminal_signals_from_a_retired_socket_spare_the_current_request`](tests/test_monitor.py#L145) (33)

**test_node_placement.py**

- [`test_synthesis_uses_separate_execution_and_result_time_limits`](tests/test_node_placement.py#L124) (695)
- [`test_worker_status_remains_responsive_during_speech_unload`](tests/test_node_placement.py#L323) (767)
- [`test_idle_cleanup_failure_does_not_skip_other_evictions`](tests/test_node_placement.py#L374) (395)
- [`test_stop_reaches_running_worker_and_late_output_is_discarded`](tests/test_node_placement.py#L581) (672)

**test_phone.py**

- [`test_hands_free_preserves_received_audio_across_loss`](tests/test_phone.py#L60) (199)
- [`test_cancelling_during_final_drain_discards_audio_and_replay`](tests/test_phone.py#L164) (167)
- [`test_native_call_and_replay_pass_original_pcm_to_the_encoder`](tests/test_phone.py#L429) (106)
- [`test_laptop_can_end_the_phone_session`](tests/test_phone.py#L591) (355)

**test_process_monitor.py**

- [`test_groups_owned_children_and_counts_each_process_once`](tests/test_process_monitor.py#L58) (116)

**test_sessions.py**

- [`test_upgraded_turns_keep_their_order_and_match_only_nearby_history`](tests/test_sessions.py#L27) (153)
- [`test_restart_distinguishes_interruption_from_uncertain_delivery`](tests/test_sessions.py#L90) (118)

**test_settings.py**

- [`test_legacy_profile_is_read_and_new_settings_are_saved_locally`](tests/test_settings.py#L13) (64)
- [`test_strict_memory_is_opt_in_and_survives_saving_a_new_voice`](tests/test_settings.py#L38) (58)

**test_speaker.py**

- [`test_prefill_counts_playable_seconds_at_the_current_speed`](tests/test_speaker.py#L28) (84)
- [`test_after_a_gap_waits_for_a_refill_before_resuming`](tests/test_speaker.py#L56) (122)
- [`test_short_reply_drains_and_a_later_render_error_is_reported`](tests/test_speaker.py#L126) (78)

**test_state.py**

- [`test_restart_does_not_retry_or_drop_delivery`](tests/test_state.py#L47) (143)

**test_supernote.py**

- [`test_child_rejects_a_malformed_file`](tests/test_supernote.py#L341) (77)
- [`test_state_uses_one_read_snapshot_while_another_monitor_replaces_the_note`](tests/test_supernote.py#L351) (91)
- [`test_existing_and_new_inbox_files_exclude_inherited_users_group`](tests/test_supernote.py#L381) (96)

**test_tasks.py**

- [`test_headless_scan_waits_for_a_stable_inbox_revision`](tests/test_tasks.py#L99) (348)
- [`test_inbox_keeps_notes_when_capture_fails`](tests/test_tasks.py#L175) (259)
- [`test_explicit_child_dependency_is_shown_once`](tests/test_tasks.py#L274) (264)
- [`test_model_output_cannot_change_worker_authority`](tests/test_tasks.py#L313) (765)
- [`test_reconciles_committed_result_without_rerunning`](tests/test_tasks.py#L350) (776)
- [`test_interrupted_attempt_is_visible_and_not_replayed`](tests/test_tasks.py#L362) (415)
- [`test_cancel_reaches_the_claimed_job_and_retains_task`](tests/test_tasks.py#L373) (777)

**test_window.py**

- [`test_small_display_caps_window_and_scrolls_the_whole_view`](tests/test_window.py#L77) (1883)
- [`test_chat_desktop_tab_groups`](tests/test_window.py#L108) (1868)
- [`test_immediate_progress_navigation_stop_and_terminal_state`](tests/test_window.py#L297) (2425)
- [`test_memory_guard_setting_applies_to_the_next_job`](tests/test_window.py#L326) (2368)
- [`test_phone_playback_destination_is_saved_and_applied_to_new_calls`](tests/test_window.py#L551) (2371)
- [`test_sst_residency_toggle_saves_and_applies_to_next_call`](tests/test_window.py#L589) (2376)
- [`test_tts_device_applies_to_preview_and_saved_call_voice`](tests/test_window.py#L620) (2397)
- [`test_uncertain_delivery_pauses_call_across_window_restart`](tests/test_window.py#L796) (2356)

**test_workspace.py**

- [`test_processes_require_the_authenticated_workspace`](tests/test_workspace.py#L303) (281)
- [`test_native_processes_expands_the_idle_codex_worker_and_sorts_live_measurements`](tests/test_workspace.py#L365) (654)
- [`test_hannah_tasks_workspace_uses_operator_auth_and_an_independent_list`](tests/test_workspace.py#L1241) (430)
- [`test_native_hannah_tasks_displays_literal_text_and_marks_done`](tests/test_workspace.py#L1253) (794)
- [`test_native_explorer_wheel_zoom_skips_icon_only_content_layout`](tests/test_workspace.py#L2098) (973)
- [`test_saved_layout_reopens_with_a_fresh_client_without_stopping_the_host`](tests/test_workspace.py#L2249) (476)
- [`test_native_minimap_drag_frames_the_rectangle_between_panels`](tests/test_workspace.py#L2820) (739)
- [`test_focus_view_exits_area_frame_before_enlarging_a_desktop_window`](tests/test_workspace.py#L2929) (712)
- [`test_native_window_resizes_workspace_and_session_composer`](tests/test_workspace.py#L3022) (681)
- [`test_native_workspace_resumes_and_map_opens_at_overview`](tests/test_workspace.py#L3246) (826)

**test_workspace_explorer.py**

- [`test_cold_root_returns_while_directory_scan_is_blocked`](tests/test_workspace_explorer.py#L33) (312)
- [`test_visible_probes_run_headlessly_and_leave_capacity_for_a_click`](tests/test_workspace_explorer.py#L80) (321)
- [`test_listing_encoding_failure_keeps_saved_rows_and_worker_capacity`](tests/test_workspace_explorer.py#L213) (331)
- [`test_panes_share_folder_checks_and_restore_independent_navigation`](tests/test_workspace_explorer.py#L240) (320)

</details>
