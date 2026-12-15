from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import socket
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep
import unittest
from unittest.mock import Mock, patch

from voice_harness.codex_startup import CodexStartup
from voice_harness.contracts import VoiceError
from voice_harness.linux_process import LinuxJob
from voice_harness.microphone import require_linux_microphone
from voice_harness.workspace_host import WorkspaceHost


class ArmadaTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "linux", "Linux native host lifecycle")
    def test_native_host_completes_and_persists_a_synthetic_text_turn(self):
        from PyQt6.QtWidgets import QApplication
        from voice_harness.workspace_app import monitor_exchange

        class Fixture(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                reply = json.dumps({"choices": [{"message": {"content": "Native fixture reply"}}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(reply)))
                self.end_headers()
                self.wfile.write(reply)

            def log_message(self, *_):
                pass

        self.app = QApplication.instance() or QApplication(["armada-fixture"])
        root = Path(self.enterContext(TemporaryDirectory()))
        server = self.enterContext(ThreadingHTTPServer(("127.0.0.1", 0), Fixture))
        Thread(target=server.serve_forever, kwargs={"poll_interval": .02}, daemon=True).start()
        self.addCleanup(server.shutdown)
        host = WorkspaceHost(root, root / "assets", monitor_exchange)

        def wait_for(check):
            deadline = monotonic() + 10
            while not check():
                self.assertLess(monotonic(), deadline, host.status())
                sleep(.04)

        def stop():
            process = host.process
            try:
                if process is not None and process.poll() is None:
                    host.stop()
                    try:
                        process.wait(timeout=4)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=3)
            finally:
                host.close()

        self.addCleanup(stop)
        self.assertEqual(host.start()["state"], "starting")
        wait_for(lambda: host.status()["state"] == "running")
        settings = {"endpoint": f"http://127.0.0.1:{server.server_port}/v1/chat/completions",
                    "model": "fixture", "stream": False, "temperature": .2, "max_tokens": 32, "credential": ""}
        profile = monitor_exchange(root, "save_model_profile", {"profile": {
            "name": "Fixture", "provider": "chat_api", "settings": settings,
        }})
        monitor_exchange(root, "session_configure", {"title": "Armada fixture", "model_id": profile["profile_id"]})
        session = monitor_exchange(root, "operator_state")["session"]
        request = {"id": session["id"], "revision": session["revision"],
                   "submission": "a" * 32, "text": "A synthetic request"}
        monitor_exchange(root, "session_send", request)

        def transcript():
            return json.dumps(monitor_exchange(root, "session_page", {"id": session["id"]})["page"])

        wait_for(lambda: "Native fixture reply" in transcript())
        host.stop()
        wait_for(lambda: host.status()["state"] == "stopped")
        self.assertEqual(host.start()["state"], "starting")
        wait_for(lambda: host.status()["state"] == "running")
        self.assertIn("Native fixture reply", transcript())

    def test_native_launchers_use_the_current_interpreter_and_local_root(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        assets = root / "assets"
        with patch("sys.platform", "linux"), patch("sys.executable", "/home/test/runtime/bin/python"):
            args, job = WorkspaceHost(root, assets, Mock()).launcher()
            self.assertEqual(args, ["/home/test/runtime/bin/python", "-m", "voice_harness", "--headless",
                                    "--root", str(root), "--assets", str(assets)])
            self.assertIsInstance(job, LinuxJob)
            args, job = CodexStartup(root, Mock()).launcher()
            self.assertEqual(args, ["/home/test/runtime/bin/python", "-m", "voice_harness.codex_service",
                                    "--root", str(root)])
            self.assertIsInstance(job, LinuxJob)

    def test_linux_capture_refuses_a_playback_monitor(self):
        with patch("voice_harness.microphone.subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = "alsa_output.platform-sound.speaker.monitor\n"
            with self.assertRaisesRegex(VoiceError, "Choose a microphone"):
                require_linux_microphone()
            run.return_value.stdout = "alsa_input.usb-microphone\n"
            require_linux_microphone()

    @unittest.skipUnless(hasattr(socket, "SO_PEERCRED"), "Linux peer credentials")
    def test_https_phone_proxy_requires_a_root_owned_unix_peer(self):
        try:
            from aiohttp.web import HTTPForbidden
            from voice_harness.phone_server import authenticated_login
        except ImportError:
            self.skipTest("Install the phone runtime")
        request = Mock(remote=None)
        request.headers.getall.return_value = ["fixture@example.invalid"]
        peer = request.transport.get_extra_info.return_value
        peer.family = socket.AF_UNIX
        for uid in (0, 1000):
            peer.getsockopt.return_value = struct.pack("3i", 10, uid, uid)
            if uid == 0:
                self.assertEqual(authenticated_login(request, "https://fixture.invalid", unix_proxy=True),
                                 "fixture@example.invalid")
            else:
                with self.assertRaises(HTTPForbidden):
                    authenticated_login(request, "https://fixture.invalid", unix_proxy=True)
        peer.family = socket.AF_INET
        peer.getsockopt.return_value = struct.pack("3i", 10, 0, 0)
        with self.assertRaises(HTTPForbidden):
            authenticated_login(request, "https://fixture.invalid", unix_proxy=True)
