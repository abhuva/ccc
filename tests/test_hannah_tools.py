from hashlib import sha256
import json
from pathlib import Path
from runpy import run_path
from subprocess import run
from tempfile import TemporaryDirectory
from threading import Event, Thread
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from uuid import uuid4

from voice_harness.contracts import DeliveryConfirmed, ReplyCompleted, ReplyText, ToolIntent, TurnRequest, VoiceError
from voice_harness.exchange import Exchange, receive_exchange
from voice_harness.hannah_tasks import HannahTasks
from voice_harness.hannah_tasks_http import HannahTasksServer
from voice_harness.hannah_tools import ACTIONS, payload, receipt, run_tool, service
from voice_harness.kin_tell import execute
from voice_harness.phone_audio import PhoneAudio
from voice_harness.provider import KindroidClient, decode_reply, history_rows, reply_events
from voice_harness.reply import receive_reply
from voice_harness.session_runtime import SessionConversation
from voice_harness.session_store import SessionStore
from voice_harness.state import State


TASK = ('<kr_action>{"type":"program","program":"hannah-tasks.add_task","input":{"title":'
        '"Test task — tool-call verification","details":"Dummy task to verify tool-call routing '
        'through the harness. Safe to delete after confirmation."}}</kr_action>')
ALARM = ('<kr_action>{"type":"program","program":"hannah-alarms.set_alarm","input":'
         '{"at":"2026-12-13T10:00:00+01:00","label":"Sunday 10 AM"}}</kr_action>')
DESTINATION = "kindroid:" + sha256(b"fixture").hexdigest()
TOKEN = "fixture_" * 5


def events(text, stop):
    return reply_events(decode_reply((bytes([b]) for b in text.encode()), stop), stop)


class HannahToolTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory()))
        self.store = SessionStore(self.path)
        self.session = self.store.get()
        self.state = State(self.path)
        self.settings = SimpleNamespace(local=self.path, reply_key=lambda name: "fixture" if name == "KIN" else TOKEN)
        self.chat = SessionConversation(self.store, self.session, self.settings, None, None, "", {}, self.store.begin)
        self.spoken, self.published = [], []
        self.config = {"kin": "KIN", "actions": list(ACTIONS), "hannah-tasks": "local",
                       "hannah-alarms": "http://127.0.0.1:8791"}
        self.configure()

    def configure(self):
        (self.path / "hannah-tools.json").write_text(json.dumps(self.config))

    def exchange(self, text):
        turn = Exchange()
        self.chat.begin(turn.id, "Fixture", "voice")
        provider = SimpleNamespace(send=lambda request, stop: events(text, stop), destination_ref=DESTINATION, tools=True)
        turn.claim(provider, self.state, session=self.chat)

        def speak(take, token, stage):
            while (chunk := take(token)) is not None:
                self.spoken.append(chunk)

        receive_exchange(provider, SimpleNamespace(speak=speak), TurnRequest("Fixture", turn_id=turn.id),
                         turn, self.state, Event(), lambda _: None, self.published.append, session=self.chat)
        self.assertIsNone(self.state.pending_delivery())
        return turn.id

    def test_examples_bytewise_and_split_stream(self):
        for text, program in [(TASK, "hannah-tasks.add_task"), (ALARM, "hannah-alarms.set_alarm")]:
            for i in range(len(text)):
                chunks = (s for s in ("Hello.\n" + text[:i], text[i:]) if s)
                result = list(reply_events(chunks, Event()))
                self.assertIsInstance(result[0], DeliveryConfirmed)
                self.assertEqual("".join(e.text for e in result if isinstance(e, ReplyText)), "Hello.\n")
                self.assertEqual(result[-2].name, program)
                self.assertIsInstance(result[-1], ReplyCompleted)
        self.assertEqual(list(events(ALARM, Event()))[1].arguments["label"], "Sunday 10 AM")
        self.assertEqual([e.text for e in events("a<b", Event()) if isinstance(e, ReplyText)], ["a", "<b"])

    def test_one_live_call_is_independent_of_surrounding_prose(self):
        for before, after in [("", " Done."), ("One moment. ", ""), ("Here: ", " I'll check."),
                              ("“", "”"), ("~~~\n", "\n~~~"), ("First.\n", "\nLast.")]:
            with self.subTest(before=before, after=after):
                result = list(events(before + TASK + after, Event()))
                self.assertEqual([e.name for e in result if isinstance(e, ToolIntent)], ["hannah-tasks.add_task"])
                self.assertEqual("".join(e.text for e in result if isinstance(e, ReplyText)), before + after)

    def test_no_handler_preserves_prose_and_inert_example(self):
        completed = []
        chunks = (part for part in ["Example.\n", TASK])
        receive_reply(None, lambda token: reply_events(chunks, token, allow_actions=False),
                      Event(), lambda _: None, lambda *_: None,
                      complete_text=lambda text, intent: completed.append((text, intent)))
        self.assertEqual(len(completed), 1)
        text, intent = completed[0]
        self.assertEqual((text, intent.name), ("Example.\n", ""))
        self.assertEqual(json.loads(intent.details)["program"], "hannah-tasks.add_task")
        self.assertFalse(HannahTasks(self.path).find_open("")["tasks"])

    def test_live_voice_and_system_receipt_survive_restart_without_reexecution(self):
        turn = self.exchange("I'll request it.\n" + TASK)
        self.assertEqual(self.spoken, ["I'll request it."])
        self.assertNotIn("kr_action", repr(self.published))
        reopened = SessionStore(self.path)
        rows, _ = reopened.transcript(self.session.id)
        self.assertEqual([m.speaker for m in rows], ["Marc", "Hannah", "System"])
        self.assertEqual(json.loads(rows[1].tool_call),
                         json.loads(TASK.removeprefix("<kr_action>").removesuffix("</kr_action>")))
        self.assertEqual(rows[1].tool_call, [m.tool_call for m in self.published if m.speaker == "Hannah"][-1])
        self.assertNotIn("tool-call", rows[1].body)
        phone = PhoneAudio("ptt")
        phone.message(rows[1])
        self.assertEqual(phone.events[-1]["tool_call"], rows[1].tool_call)
        self.assertEqual(phone.events[-1]["body"].strip(), "I'll request it.")
        self.assertIn("Saved task", rows[-1].body)
        self.assertEqual(reopened.latest_reply(self.session.id).strip(), "I'll request it.")
        intent = list(events(TASK, Event()))[1]
        self.assertIsNone(run_tool(reopened, self.settings, turn, DESTINATION, intent, Event(), print))
        self.assertEqual(len(HannahTasks(self.path).find_open("")["tasks"]), 1)

    def test_alarm_list_reaches_kin_tell_only_after_dispatch_and_sharing(self):
        program = "hannah-alarms.list_alarms"
        call = '<kr_action>{"type":"program","program":"hannah-alarms.list_alarms","input":{}}</kr_action>'
        alarm = dict(id=str(uuid4()), displayAt="Sunday 10:00", label="Fixture alarm")
        (self.path / "receiver.json").write_text(json.dumps(dict(secret="a" * 64, kin="fixture", version=0)))
        (self.path / "hannah-reports.json").write_text(json.dumps(dict(
            enabled=True, webhook="https://in.kinusercontent.com/fixture", sources=[program])))

        def phone(connection, token, group, data):
            self.assertEqual((group, data["action"]), ("hannah-alarms", "list"))
            return dict(requestId=data["requestId"], state="applied", alarms=[alarm])

        with patch("voice_harness.hannah_tools.post", side_effect=phone) as send:
            self.exchange(call)
            self.assertIn(alarm["id"], self.published[-1].body)
            self.assertEqual(execute(self.path, {"action": "read"})["total"], 0)
            self.config["report_actions"] = [program]
            self.configure()
            send.reset_mock()
            self.exchange("I'll check. " + call + " One moment.")
            send.assert_called_once()
            self.assertNotIn("kr_action", "".join(self.spoken))

        panel = execute(self.path, {"action": "read"})
        self.assertEqual(panel["total"], 2)
        heading, item = panel["observations"]
        self.assertIn("Phone alarms", heading["text"])
        self.assertEqual(item["source"], program)
        self.assertEqual(item["expires"] - item["observed"], 1800)
        self.assertIn("Sunday 10:00 Fixture alarm", item["text"])
        self.assertIn(alarm["id"], item["text"])
        self.assertIn(alarm["id"], panel["reports"][item["slot"] - 1]["next"]["text"])

    def test_only_tool_and_private_http_requests(self):
        server = self.enterContext(HannahTasksServer(self.path, 0, TOKEN))
        Thread(target=server.serve_forever, kwargs={"poll_interval": .025}, daemon=True).start()
        self.addCleanup(server.shutdown)
        self.config["hannah-tasks"] = f"http://127.0.0.1:{server.server_port}"
        self.configure()
        self.exchange(TASK)
        self.assertEqual(self.spoken, [])
        self.assertEqual(self.store.latest_reply(self.session.id), "")
        task = HannahTasks(self.path).find_open("")["tasks"][0]
        self.assertIn("—", task["title"])
        self.assertEqual(self.published[-1].speaker, "System")

    def test_invalid_multiple_disabled_wrong_kin_and_interrupted(self):
        for raw in [TASK[:-4], TASK + TASK, "First " + TASK + " then " + ALARM,
                    TASK.replace("Test task", "</kr_action> hidden tool-call"),
                    TASK.replace('"title":', '"title":"x","title":'), TASK.replace("add_task", "delete_task"),
                    TASK.replace('"input":{', '"input":{"action":"update",')]:
            self.exchange(raw)
            self.assertIn("No local action", self.store.transcript(self.session.id)[0][-1].body)
        with self.assertRaises(VoiceError):
            self.exchange(TASK + "<<HTTP_ERROR>>")
        self.config["kin"] = "OTHER"
        self.configure()
        self.exchange(TASK)
        (self.path / "hannah-tools.json").unlink()
        self.exchange(TASK)
        self.assertFalse(HannahTasks(self.path).find_open("")["tasks"])
        self.assertNotIn("tool-call", "".join(self.spoken))

    def test_crash_and_cancel_never_resubmit(self):
        intent = list(events(TASK, Event()))[1]
        for crash in (True, False):
            turn = uuid4().hex
            self.chat.begin(turn, "Fixture", "typed")
            self.chat.delivery_destination(turn, DESTINATION)
            self.chat.confirm_delivery(turn)
            self.chat.settle(turn, "complete")
            if crash:
                self.assertTrue(self.store.claim_tool(turn, DESTINATION, uuid4().hex, intent.name))
            else:
                stop = Event()
                self.chat.run_tool(turn, DESTINATION, intent, stop, lambda _: stop.set())
            db = SessionStore(self.path)
            self.assertIsNone(run_tool(db, self.settings, turn, DESTINATION, intent, Event(), print))
            message = db.transcript(self.session.id)[0][-1]
            self.assertIn("unconfirmed" if crash else "cancelled", message.body)
        self.assertFalse(HannahTasks(self.path).find_open("")["tasks"])

    def test_alarm_lost_response_and_phone_receipts(self):
        with patch("voice_harness.hannah_tools.post", side_effect=TimeoutError) as send:
            self.exchange(ALARM)
            send.assert_called_once()
            request = send.call_args.args[-1]["requestId"]
        self.assertIn("unconfirmed", self.published[-1].body)
        self.assertIn(request, self.published[-1].body)
        intent = list(events(ALARM, Event()))[1]
        self.assertEqual(payload(intent, request)["action"], "set")
        for state in ("queued", "rejected", "expired"):
            self.assertEqual(receipt(intent, request, dict(requestId=request, state=state))[0], state)
        alarm = dict(id=str(uuid4()), at=1800000000000)
        result = dict(state="applied", requestId=request, alarm=alarm)
        self.assertIn("Phone confirmed", receipt(intent, request, result)[1])
        with self.assertRaises(ValueError):
            receipt(intent, "other", result)

    def test_history_is_inert_and_destinations_are_scoped(self):
        client = SimpleNamespace(kin="fixture", key="fixture", manager=None, cooldown={})
        with patch("voice_harness.provider.stream_reply", return_value=(chunk for chunk in [TASK])):
            echoed = list(KindroidClient.send(client, TurnRequest(TASK), Event()))
        self.assertEqual(echoed, [DeliveryConfirmed(), ToolIntent("", {}), ReplyCompleted()])
        self.assertIn("hannah-tasks.add_task", echoed[1].details)
        page = history_rows({"messages": [
            {"message": TASK, "timestamp": 1, "sender": "ai"},
            {"message": ALARM + "\nHi", "timestamp": 2, "sender": "ai"},
            {"message": TASK, "timestamp": 3, "sender": "user"}]}, 0)
        self.store.save_kindroid_history(self.session, DESTINATION, page)
        messages, _ = self.store.transcript(self.session.id)
        self.assertEqual([m.body for m in messages], ["", "Hi", TASK])
        self.assertEqual(json.loads(messages[0].tool_call)["program"], "hannah-tasks.add_task")
        self.assertEqual(json.loads(messages[1].tool_call)["input"]["label"], "Sunday 10 AM")
        self.assertFalse(messages[2].tool_call)
        self.assertFalse(HannahTasks(self.path).find_open("")["tasks"])
        for url in ("http://example.org:8080", "https://example.org:443", "https://a.b.ts.net:443/path",
                    "https://user@a.b.ts.net:443", "http://127.0.0.1:80?evil"):
            with self.assertRaises(ValueError):
                service(url, TOKEN)

    def test_intent_programs_keep_schemas_but_never_send(self):
        root = Path("integrations/kindroid/intents")
        run_path(str(root / "build.py"))["build"](self.path)
        names = set()
        for app in ("hannah-tasks", "hannah-alarms"):
            folder = self.path / app
            manifest = json.loads((folder / "kin.json").read_text("utf-8"))
            self.assertEqual(manifest["grants"], [])
            names.update(app + "." + a["name"] for a in manifest["actions"])
            result = run(["node", "-e", """
                const assert = require('node:assert/strict');
                const calls = [];
                require('node:child_process').execFileSync = (...args) => calls.push(args);
                require('./main.js');
                assert.equal(calls.length, 1);
                assert.equal(calls[0][0], 'kin');
                assert.equal(calls[0][1][0], 'end');
                assert.match(calls[0][1][1], /Outcome unknown/);
            """], input=json.dumps({"trigger": "action", "action": manifest["actions"][0]["name"], "input": {}}),
                         text=True, cwd=folder, capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(names, ACTIONS.keys())
