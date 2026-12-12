from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from time import time
import unittest
from unittest.mock import patch

from voice_harness.context_reports import ContextStore, Observation, make_reports
from voice_harness.hannah_tools import report_receipt
from voice_harness.kindroid_reports import publish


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
