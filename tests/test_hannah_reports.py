from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from time import time
import unittest
from unittest.mock import patch

from voice_harness.context_reports import ContextStore, MANUAL, Observation, make_reports
from voice_harness.hannah_tools import report_receipt
from voice_harness.kindroid_reports import main, publish
from voice_harness.kin_tell import execute
from voice_harness.workspace_kin_tell import request
from voice_harness.contracts import VoiceError


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.store = ContextStore(self.root)
        self.now = int(time())
        self.receiver = dict(secret="a" * 64, kin="fixture", version=0)
        self.config = dict(webhook="https://in.kinusercontent.com/fixture", enabled=True,
                           sources=["phone", "watch", "hannah-tasks.add_task"])
        (self.root / "receiver.json").write_text(json.dumps(self.receiver))
        (self.root / "hannah-reports.json").write_text(json.dumps(self.config))

    def test_expiry_delayed_observations_and_visibility(self):
        def observe(source, text, life, *, offset=0, share=True):
            self.store.observe(Observation(source, "last", text, self.now + offset, life, share=share))

        observe("phone", "Home", 7200)
        observe("phone", "Stale", 5000, offset=-60)
        observe("watch", "Pulse 70", 300)
        observe("external", "Unapproved", 500)
        observe("private", "Private", 500, share=False)
        report_receipt(self.root, "kindroid:another", "hannah-tasks.add_task", "receipt", "Other person's task")
        with patch("voice_harness.kindroid_reports.send") as send:
            self.assertEqual(publish(self.root), 1)
            change = send.call_args.args[2]["reports"][0]
            self.assertEqual(change["until"], self.now + 300)
            self.assertIn("Pulse 70", change["text"])
            self.assertIn("Home", change["text"])
            for bad in ["Other person's", "Unapproved", "Private", "Stale"]:
                self.assertNotIn(bad, change["text"])
            self.assertEqual(publish(self.root), 0)
            send.assert_called_once()
            with patch("voice_harness.kindroid_reports.time.time", return_value=self.now + 301):
                self.assertEqual(publish(self.root), 1)
                self.assertNotIn("Pulse", send.call_args.args[2]["reports"][0]["text"])
            with patch("voice_harness.kindroid_reports.time.time", return_value=self.now + 7201):
                self.assertEqual(publish(self.root), 1)
                self.assertEqual(send.call_args.args[2]["reports"],
                                 [{"key": "harness_report_01", "text": "", "until": 0}])
                self.assertEqual(publish(self.root), 0)

    def test_operator_notes_preview_ack_pause_and_delete(self):
        state = execute(self.root, {"action": "read"})
        self.assertEqual(len(state["reports"]), 6)
        scope = state["scope"]
        create = dict(action="add", id="a" * 32, text="Home <img>", lifetime=3600,
                      priority=67, share=False, scope=scope)
        private = execute(self.root, create)
        self.assertEqual(private["changes"], 0)
        item = private["observations"][0]
        self.assertIn("error", execute(self.root, create))
        update = dict(create, action="edit", revision=item["revision"], lifetime=0, share=True, text="At home")
        preview = execute(self.root, update)
        self.assertIn("error", execute(self.root, update))
        self.assertEqual(preview["observations"][0]["expires"], item["expires"])
        self.assertEqual(preview["observations"][0]["slot"], 1)
        self.assertEqual(preview["changes"], 1)
        self.assertNotIn(self.receiver["secret"], json.dumps(preview))
        self.assertNotIn(self.config["webhook"], json.dumps(preview))
        with patch("voice_harness.kindroid_reports.send") as send:
            sent = execute(self.root, dict(action="sync", scope=scope))
            self.assertEqual(sent["synced"], 1)
            self.assertTrue(sent["checked"] and sent["acknowledged"])
            self.assertEqual(sent["reports"][0]["sent"], preview["reports"][0]["next"])
            self.assertEqual(sent["reports"][0]["sent"]["text"], send.call_args.args[2]["reports"][0]["text"])
            toggle = dict(action="source", scope=scope, source=item["source"], enabled=False)
            paused = execute(self.root, toggle)
            self.assertFalse(paused["reports"][0]["next"])
            self.assertTrue(paused["reports"][0]["sent"])
            self.assertEqual(publish(self.root), 1)
            self.assertEqual(send.call_args.args[2]["reports"][0]["text"], "")
            self.assertEqual(execute(self.root, dict(toggle, enabled=True))["changes"], 1)
        remove = dict(action="delete", scope=scope, revision=preview["observations"][0]["revision"])
        self.assertEqual(execute(self.root, remove)["total"], 0)
        self.assertIn("error", execute(self.root, remove))

    def test_producer_cannot_publish_or_replace_a_note_under_the_manual_source(self):
        from hashlib import sha256
        audience = "kindroid:" + sha256(b"fixture").hexdigest()
        scope = execute(self.root, {"action": "read"})["scope"]
        create = dict(action="add", id="a" * 32, text="Private", lifetime=600,
                      priority=50, share=False, scope=scope)
        with patch("voice_harness.kin_tell.time.time", return_value=self.now):
            execute(self.root, create)
        with self.assertRaises(ValueError):
            self.store.observe(Observation(MANUAL, create["id"], "Replacement", self.now, 600,
                                         share=True, audience=audience))
        state = execute(self.root, {"action": "read"})
        self.assertEqual(state["observations"][0]["text"], "Private")
        self.assertEqual(state["changes"], 0)

    def test_operator_cannot_grant_new_sources_cross_audiences_or_retry_unknown_delivery(self):
        self.store.observe(Observation("phone", "a", "Here", self.now, 500, share=True))
        self.store.observe(Observation("watch", "b", "Private", self.now, 500))
        self.store.observe(Observation("phone", "c", "Another Kin", self.now, 500, share=True, audience="other"))
        state = execute(self.root, {"action": "read"})
        self.assertEqual(state["total"], 2)
        self.assertNotIn("Another Kin", str(state))
        scope = state["scope"]
        self.assertIn("error", execute(self.root, dict(action="source", scope=scope, source="other", enabled=True)))
        self.assertIn("error", execute(self.root, dict(action="edit", scope=scope, share=True,
                      revision=state["observations"][1]["revision"], text="Changed", priority=1, lifetime=60)))
        with patch("voice_harness.kindroid_reports.send", side_effect=TimeoutError) as send:
            self.assertIn("error", execute(self.root, dict(action="sync", scope="wrong")))
            lost = execute(self.root, dict(action="sync", scope=scope))
            self.assertTrue(lost["pending"])
            self.assertEqual(lost["pending"], execute(self.root, dict(action="sync", scope=scope))["pending"])
            send.assert_called_once()

    def test_office_route_is_pinned_and_never_falls_back_to_local_data(self):
        route = self.root / "kin-tell-office.json"
        route.write_text(json.dumps({"host": "office-pc"}))
        with patch("voice_harness.workspace_kin_tell.subprocess.run") as ssh:
            ssh.return_value.stdout = b'{"total":7}'
            text = "Private <script> input"
            self.assertEqual(request(self.root, {"text": text})["host"], "Office PC")
            self.assertNotIn(text, repr(ssh.call_args.args))
            self.assertIn(text.encode(), ssh.call_args.kwargs["input"])
            ssh.side_effect = TimeoutError
            with self.assertRaises(VoiceError):
                request(self.root, {"action": "read"})
            route.write_text(json.dumps({"host": "unexpected"}))
            with self.assertRaises(VoiceError):
                request(self.root, {"action": "read"})
            self.assertEqual(ssh.call_count, 2)

    def test_expired_receipts_are_pruned_even_without_a_publisher(self):
        self.store.observe(Observation("phone", "first", "Old", self.now, 60))
        with patch("voice_harness.context_reports.time.time", return_value=self.now + 61):
            self.store.observe(Observation("phone", "late", "Expired", self.now, 60))
            self.store.observe(Observation("phone", "new", "Current", self.now + 60, 60))
        with self.store.connect() as db:
            self.assertEqual(db.execute("SELECT text FROM observation").fetchall(), [("Current",)])

    def test_six_slots_bound_and_stable(self):
        facts = [Observation("sensor", str(i), "🎶" * 20, self.now, 5000, share=True) for i in range(120)]
        slots = make_reports(facts, {}, self.now)
        self.assertEqual(len(slots), 6)
        self.assertGreater(sum(len(s["members"]) for s in slots.values()), 70)
        for slot in slots.values():
            self.assertLessEqual(len(slot["text"].encode("utf-16-le")), 2000)
        changed = make_reports(facts[1:75], slots, self.now + 60)
        self.assertEqual(slots["harness_report_02"], changed["harness_report_02"])

    def test_crash_lost_ack_and_concurrent_claim(self):
        self.store.observe(Observation("phone", "place", "Home", self.now, 600, share=True))
        with patch("voice_harness.kindroid_reports.send", side_effect=TimeoutError) as send:
            with ThreadPoolExecutor(2) as pool:
                for job in [pool.submit(publish, self.root) for _ in range(2)]:
                    with self.assertRaises(RuntimeError):
                        job.result()
            with self.assertRaises(RuntimeError):
                publish(self.root)
            send.assert_called_once()
            version = send.call_args.args[2]["version"]
            with self.assertRaises(ValueError):
                publish(self.root, resolve=version + 1)
            publish(self.root, resolve=version)
            send.assert_called_once()
        with patch("voice_harness.kindroid_reports.send"):
            self.assertEqual(publish(self.root), 6)
            with self.assertRaises(ValueError):
                publish(self.root, resolve=0)
            self.assertEqual(publish(self.root), 0)

    def test_blocked_watcher_check_updates_activity_without_retrying_or_clearing_claim(self):
        self.store.observe(Observation("phone", "place", "Home", self.now, 3600, share=True))
        with patch("voice_harness.kindroid_reports.send", side_effect=TimeoutError) as send:
            with self.assertRaises(RuntimeError):
                publish(self.root)
            version = send.call_args.args[2]["version"]
            with patch("voice_harness.kindroid_reports.time.time", return_value=self.now + 300):
                with self.assertRaises(RuntimeError):
                    publish(self.root)
                state = execute(self.root, {"action": "read"})
            self.assertEqual(state["checked"], self.now + 300)
            self.assertEqual(state["pending"], version)
            self.assertIsNone(state["acknowledged"])
            send.assert_called_once()

    def test_watcher_stays_available_but_never_retries_unconfirmed_delivery(self):
        self.store.observe(Observation("phone", "place", "Home", self.now, 3600, share=True))
        with (patch("sys.argv", ["reports", "--state", str(self.root), "--watch"]),
              patch("voice_harness.kindroid_reports.send", side_effect=TimeoutError) as send,
              patch("voice_harness.kindroid_reports.time.sleep", side_effect=[None, KeyboardInterrupt]),
              patch("builtins.print")):
            with self.assertRaises(KeyboardInterrupt):
                main()
            send.assert_called_once()
            self.assertTrue(execute(self.root, {"action": "read"})["pending"])

    def test_signed_webhook_through_receiver_rejects_replay_and_forgery(self):
        from hashlib import sha256
        audience = "kindroid:" + sha256(b"fixture").hexdigest()
        report_receipt(self.root, audience, "hannah-tasks.add_task", "receipt", "Fixture saved — ok")
        with patch("voice_harness.kindroid_reports.HTTPSConnection") as factory:
            connection = factory.return_value
            response = connection.getresponse.return_value
            response.status = 200

            def check_response(_limit):
                method, path, body, headers = connection.request.call_args.args
                self.assertEqual((method, path), ("POST", "/fixture"))
                data = {"body": body, "receiver": self.receiver, "expected": expected}
                result = run(["node", str(Path(__file__).with_name("hannah_reports_app.test.cjs"))],
                             input=json.dumps(data), capture_output=True, timeout=6, encoding="utf-8")
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout.encode()

            response.read.side_effect = check_response
            expected = 1
            self.assertEqual(publish(self.root), 1)
            connection.request.assert_called_once()
            self.assertEqual(publish(self.root), 0)
            for i in range(6):
                self.store.observe(Observation("phone", str(i), "日" * 890, self.now, 600, priority=100, share=True))
            expected = 6
            self.assertEqual(publish(self.root), 6)
