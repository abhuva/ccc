from contextlib import nullcontext
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from browser_fixture import capture_errors, run_javascript
from PyQt6 import sip
from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QFont, QImage, QPainter, QPdfWriter
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from voice_harness.contracts import VoiceError
from voice_harness.ocr_convert import MODEL, REVISION
from voice_harness.office_ocr import OfficeOCR, _convert_shared, _receive, _shared_source
from voice_harness.workspace_app import WorkspaceServer
from voice_harness.workspace_ocr import MIB, OCRInterrupted, WorkspaceOCR, run_conversion

try:
    from voice_harness.workspace_window import WorkspaceWindow
except ImportError:
    WorkspaceWindow = None


class DetachedJobTests(unittest.TestCase):
    def test_index_survives_client_close_and_is_visible_to_a_new_client(self):
        from voice_harness.code_graph import git
        from voice_harness.workspace_jobs import clients
        from PyQt6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication(["workspace-jobs-test"])
        root = Path(self.enterContext(TemporaryDirectory()))
        git(root, "init", "-q")
        package = root / "src" / "voice_harness"
        package.mkdir(parents=True)
        (package / "call.py").write_text("def call(): pass", encoding="utf-8")
        git(root, "add", "src")
        git(root, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
            "-c", "core.hooksPath=" + str(root / "no-hooks"), "commit", "-qm", "Fixture")
        graph, ocr, notes = clients(root)
        try:
            self.assertEqual(graph.start("HEAD")["status"], "running")
            graph.close()
            other, _, _ = clients(root)
            deadline = monotonic() + 8
            while (state := other.current()["build"])["status"] in ("running", "finalizing"):
                self.assertLess(monotonic(), deadline)
                QTest.qWait(20)
            self.assertEqual(state["status"], "completed", state)
            self.assertEqual(state["files"], 1)
            self.assertIsNone(ocr.current()["job"])
            self.assertIsNone(notes.current()["job"])
        finally:
            if graph.service.process and graph.service.process.poll() is None:
                graph.service.request("shutdown")
                graph.service.process.wait(4)


class OCRJobs(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.source = self.root / "Test image.png"
        self.source.touch()

    def test_only_one_job_can_run_and_cancelled_job_keeps_its_status(self):
        started = Event()

        def convert(source, output, stop, progress):
            progress("Recognizing fixture…", None)
            started.set()
            stop.wait(4)
            raise OCRInterrupted

        worker = WorkspaceOCR(self.root / "ocr", convert)
        self.addCleanup(worker.close)
        worker.select(self.source)
        job = worker.start(worker.current()["selection"]["id"])["job"]
        self.assertTrue(started.wait(3))
        peer = WorkspaceOCR(worker.directory)
        self.assertEqual(peer.current()["job"]["state"], "running")
        peer.select(self.source)
        with self.assertRaisesRegex(VoiceError, "Another Monitor"):
            peer.start(peer.current()["selection"]["id"])
        self.assertEqual(worker.cancel("old-job")["job"]["state"], "running")
        thread = worker.worker
        self.assertEqual(worker.cancel(job["id"])["job"]["state"], "cancelling")
        thread.join(3)
        self.assertEqual(peer.current()["job"]["state"], "cancelled")
        with self.assertRaisesRegex(VoiceError, "no longer available"):
            peer.result(job["id"], "md")

    def test_restoring_an_abandoned_claim_reports_the_interruption(self):
        worker = WorkspaceOCR(self.root / "ocr")
        worker.directory.mkdir()
        worker.record.write_text(json.dumps({"id": "0" * 32, "name": self.source.name, "state": "running"}))
        self.assertEqual(worker.current()["job"]["state"], "interrupted")
        self.assertEqual(json.loads(worker.record.read_bytes())["state"], "interrupted")

    def test_child_exit_preserves_its_final_page_count(self):
        home = self.root / "DoclingV2"
        python = home / "venv" / "Scripts" / "python.exe"
        weights = home / "hub" / f"models--{MODEL.replace('/', '--')}" / "snapshots" / REVISION / "model.safetensors"
        for path in (python, weights):
            path.parent.mkdir(parents=True)
            path.touch()
        progress_path = self.root / "progress.json"

        class Child:
            def poll(self):
                progress_path.write_text('{"stage":"exporting","pages":3}', encoding="utf-8")
                return 0

        for device in ("cuda", "cpu"):
            with self.subTest(device=device):
                if device == "cpu":
                    (home / "device.txt").write_text("cpu\n", encoding="utf-8")
                published = []
                with (patch.dict(os.environ, {"LOCALAPPDATA": str(self.root)}),
                      patch("voice_harness.ocr_runner.available_memory", return_value=8 * 1024 * MIB),
                      patch("voice_harness.ocr_runner.available_nvidia_vram", return_value=8 * 1024 * MIB) as vram,
                      patch("voice_harness.ocr_runner.gpu_slot", return_value=nullcontext()) as lease,
                      patch("voice_harness.ocr_runner.process_group", return_value=nullcontext((None, None))),
                      patch("voice_harness.ocr_runner.child_process", return_value=nullcontext(Child())) as child):
                    result = run_conversion(self.source, self.root, Event(), lambda _, pages: published.append(pages))
                self.assertEqual(result, (False, 3))
                self.assertEqual(published, [3])
                self.assertEqual(child.call_args.args[0][-1], device)
                self.assertEqual(vram.call_count, int(device == "cuda"))
                self.assertEqual(lease.call_count, int(device == "cuda"))


class OfficeOCRJobs(unittest.TestCase):
    def test_installer_includes_the_ocr_worker_relative_imports(self):
        import ast
        import re
        root = Path(__file__).resolve().parents[1]
        script = (root / "scripts/install-office-ocr.ps1").read_text("utf-8")
        manifest = script.split("$names = @(", 1)[1].split(")", 1)[0]
        modules = set(re.findall("'([a-z0-9_]+)'", manifest))
        self.assertIn("office_ocr", modules)
        for module in modules:
            path = root / "src/voice_harness" / (module + ".py")
            for node in ast.walk(ast.parse(path.read_text("utf-8"))):
                if isinstance(node, ast.ImportFrom) and node.level:
                    self.assertIn(node.module, modules, module)

    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.shared = self.root / "Nextcloud"
        self.shared.mkdir()
        self.source = self.shared / "Garten Übersicht.png"
        self.source.write_bytes(b"synthetic scan")
        self.request = {"job": "0" * 32, "path": self.source.name, "model": MODEL, "revision": REVISION,
                        "sha256": sha256(self.source.read_bytes()).hexdigest()}

    def test_idle_service_rechecks_the_destination_before_conversion(self):
        from voice_harness.workspace_jobs import JobService
        config = self.root / "var" / "ocr-office.json"
        config.parent.mkdir()

        def configure(host):
            config.write_text(json.dumps({"ssh_host": host, "nextcloud_root": str(self.shared)}), encoding="utf-8")

        configure("office-pc")
        service = JobService(self.root, lambda: None)
        self.addCleanup(service.close)
        request = {"destination": ["office-pc", str(self.shared)], "path": str(self.source)}
        configure("office-new")
        with patch.object(WorkspaceOCR, "start") as start:
            with self.assertRaisesRegex(VoiceError, "destination changed"):
                service.dispatch("convert", request)
            start.assert_not_called()
            request["destination"][0] = "office-new"
            service.dispatch("convert", request)
            start.assert_called_once()
            self.assertEqual(service.ocr.office.host, "office-new")
            with patch.object(service.ocr, "worker", object()):
                config.unlink()
                with self.assertRaisesRegex(VoiceError, "Wait"):
                    service.dispatch("convert", request)
                self.assertEqual(service.ocr.office.host, "office-new")

    def test_only_the_matching_document_is_staged_and_exports_return_under_the_job_id(self):
        def convert(source, output, stop, progress):
            self.assertNotEqual(source, self.source)
            self.assertEqual(source.read_bytes(), self.source.read_bytes())
            progress("Recognizing fixture…", None)
            for name in ("md", "json", "html"):
                (output / f"result.{name}").write_bytes(f"export {name} Ä".encode())
            return False, 1

        wire = BytesIO()
        _convert_shared(self.request, self.shared, wire, Event(), convert)
        wire.seek(0)
        messages = []
        self.assertEqual(_receive(wire, self.request["job"], self.root, Event(),
                                  lambda message, pages: messages.append((message, pages))), (False, 1))
        self.assertEqual(messages[-1], ("Receiving exports from Office PC…", 1))
        for name in ("md", "json", "html"):
            self.assertEqual((self.root / f"result.{name}").read_text(encoding="utf-8"), f"export {name} Ä")

    def test_rejects_unsynced_versions_and_paths_outside_the_approved_root(self):
        for name in ("../escape.pdf", "/absolute.pdf", r"folder\escape.pdf", "scan.pdf:other"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                _shared_source(self.shared, name)
        with self.assertRaisesRegex(VoiceError, "has not synced"):
            _shared_source(self.shared, "missing.pdf")
        self.source.write_bytes(b"newer synthetic scan")
        with self.assertRaisesRegex(VoiceError, "different version"):
            _convert_shared(self.request, self.shared, BytesIO(), Event(),
                            lambda *_: self.fail("An unsynced document reached Docling."))

    def test_rejects_a_symlink_to_a_document_outside_the_shared_root_before_reading_it(self):
        outside = self.root / "outside.png"
        outside.write_bytes(b"synthetic document outside the shared folder")
        link = self.shared / "linked.png"
        try:
            link.symlink_to(outside)
        except (NotImplementedError, OSError) as exc:
            self.skipTest(f"Creating a file symlink is unavailable: {exc}")

        config = self.root / "ocr-office.json"
        config.write_text(json.dumps({"ssh_host": "office-pc", "nextcloud_root": str(self.shared)}),
                          encoding="utf-8")
        worker = WorkspaceOCR(self.root / "ocr")
        with self.assertRaisesRegex(VoiceError, "inside the shared Nextcloud folder"):
            worker.select(link)
        worker.select(self.source)
        self.assertEqual(worker.current()["selection"]["name"], self.source.name)

        office = OfficeOCR.load(config)
        with patch("voice_harness.office_ocr._source_hash") as read_source:
            with self.assertRaisesRegex(VoiceError, "inside the shared Nextcloud folder"):
                office.convert(link, self.root, Event(), lambda *_: None)
            with self.assertRaisesRegex(VoiceError, "inside its shared Nextcloud folder"):
                _convert_shared({**self.request, "path": link.name}, self.shared, BytesIO(), Event(),
                                lambda *_: self.fail("A document outside the shared folder reached Docling."))
        read_source.assert_not_called()


@unittest.skipIf(WorkspaceWindow is None, "Install the Monitor runtime to check the embedded window")
class OCRPanel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["voice-harness-ocr-tests"])

    def setUp(self):
        if not self.app.arguments():
            self.skipTest("Run this module separately to initialize WebEngine with a program name")
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.server = self.enterContext(WorkspaceServer(self.root))
        thread = Thread(target=self.server.serve_forever, kwargs={"poll_interval": .025}, daemon=True)
        thread.start()
        self.addCleanup(self.server.shutdown)
        capture_errors(self)
        self.window = WorkspaceWindow(self.server.origin, self.server.token, self.app,
                                      choose_ocr=self.server.ocr.select)
        self.addCleanup(sip.delete, self.window)

    def request(self, path, *, auth=True):
        headers = {"Authorization": f"Bearer {self.server.token}"} if auth else {}
        with urlopen(Request(self.server.origin + path, headers=headers), timeout=3) as reply:
            return json.load(reply)

    def js(self, code):
        return run_javascript(self.window.web_view.page(), code)

    def wait_for(self, code, timeout=7):
        deadline = monotonic() + timeout
        while not self.js(code):
            self.assertLess(monotonic(), deadline, code)
            QTest.qWait(20)

    def open_ocr(self, before_launch=None):
        self.window.show()
        self.window.load_workspace()
        self.wait_for("document.querySelector('#workspace-sidebar-toggle')?.disabled === false")
        self.js("document.querySelector('#workspace-sidebar-toggle').click()")
        launch = "document.querySelector('#workspace-sidebar [data-panel=ocr]')"
        self.wait_for("!!" + launch)
        if before_launch:
            self.js(before_launch)
        self.js(launch + ".click()")
        self.wait_for("document.querySelector('.ocr-toolbar button')?.disabled === false")

    def choose_and_run(self, source):
        with patch("voice_harness.workspace_window.QFileDialog.getOpenFileName", return_value=(str(source), "")):
            browser = self.window.web_view.focusProxy() or self.window.web_view
            browser.setFocus()
            self.js("document.querySelector('.ocr-toolbar button').focus()")
            QTest.keyClick(browser, Qt.Key.Key_Space)
            self.wait_for(f"document.querySelector('.ocr-filename')?.textContent === {json.dumps(source.name)} "
                          "&& document.querySelector('.ocr-toolbar .primary')?.disabled === false")
        self.js("document.querySelector('.ocr-toolbar .primary').click()")

    def output(self, label):
        self.js(f"""[...document.querySelectorAll('.ocr-results button')]
                   .find(node => node.textContent === {json.dumps(label)}).click()""")

    def test_panel_selects_a_file_and_displays_all_three_exports(self):
        source = self.root / "Synthetic scan.pdf"
        source.touch()
        release = Event()
        self.addCleanup(release.set)

        def convert(selected, output, stop, progress):
            self.assertEqual(selected, source.resolve())
            progress("Recognizing fixture…", None)
            if not release.wait(5):
                raise VoiceError("Fixture timed out.")
            (output / "result.md").write_text("# Synthetic heading", encoding="utf-8")
            (output / "result.json").write_text('{"text":"Synthetic JSON"}', encoding="utf-8")
            (output / "result.html").write_text(
                '<html><body><h1 onclick="window.ocrExecuted=true">Synthetic HTML</h1>'
                '<script>window.ocrExecuted=true</script><img src="/workspace.js"></body></html>', encoding="utf-8")
            return False, 1

        self.server.ocr.convert = convert
        with self.assertRaises(HTTPError) as denied:
            self.request("/api/ocr", auth=False)
        self.assertEqual(denied.exception.code, 403)
        self.open_ocr("""
            window.ocrFetch = window.fetch;
            window.fetch = (...args) => {
                if (args[0] === '/api/ocr' && !window.ocrStatusFailed) {
                    window.ocrStatusFailed = true;
                    return Promise.reject(new Error('Fixture status read failed.'));
                }
                return window.ocrFetch(...args);
            };
        """)
        self.assertTrue(self.js("window.ocrStatusFailed"))
        self.choose_and_run(source)
        try:
            self.wait_for("document.querySelector('.ocr-panel [role=status]').textContent.includes('Recognizing fixture')")
            self.assertTrue(self.js("document.querySelector('.ocr-toolbar .primary').disabled"))
        finally:
            release.set()
        self.wait_for("document.querySelector('.ocr-source')?.textContent === '# Synthetic heading'")
        self.output("JSON")
        self.wait_for("document.querySelector('.ocr-source')?.textContent.includes('Synthetic JSON')")
        self.js("""
            window.fetch = (...args) => {
                if (args[0].endsWith('/html') && !window.ocrHtmlFailed) {
                    window.ocrHtmlFailed = true;
                    return Promise.reject(new Error('Fixture HTML read failed.'));
                }
                return window.ocrFetch(...args);
            };
        """)
        self.output("HTML")
        self.wait_for("document.querySelector('.ocr-results [role=status]').textContent === 'Fixture HTML read failed.'")
        self.output("HTML")
        self.wait_for("document.querySelector('.ocr-html h1')?.textContent === 'Synthetic HTML'")
        self.assertFalse(self.js("!!document.querySelector('.ocr-html script, .ocr-html img, .ocr-html [onclick]')"))
        self.assertIn("<script>", self.js("document.querySelector('.ocr-html-source pre').textContent"))
        self.js("""
            window.fetch = (...args) => {
                if (args[0].endsWith('/md') && !window.releaseOldMarkdown) {
                    return new Promise(resolve => {
                        window.releaseOldMarkdown = () => resolve({ ok: true, async json() {
                            window.staleMarkdownRead = true;
                            return { text: 'Stale Markdown' };
                        }});
                    });
                }
                return window.ocrFetch(...args);
            };
        """)
        self.output("Markdown")
        self.wait_for("!!window.releaseOldMarkdown")
        self.output("HTML")
        self.output("Markdown")
        self.wait_for("document.querySelector('.ocr-source')?.textContent === '# Synthetic heading'")
        self.js("window.releaseOldMarkdown()")
        self.wait_for("window.staleMarkdownRead === true")
        self.assertEqual(self.js("[...document.querySelectorAll('.ocr-output pre')].map(node => node.textContent)"),
                         ["# Synthetic heading"])
        job = self.request("/api/ocr")["job"]
        self.assertEqual(job["pages"], 1)
        self.assertEqual(self.request(f"/api/ocr/{job['id']}/md")["text"], "# Synthetic heading")

    @unittest.skipUnless(os.environ.get("VOICE_HARNESS_MODEL_FIXTURE"), "Run with -LocalModels to use installed Docling")
    def test_installed_model_recognizes_an_image_and_a_scanned_pdf_in_monitor(self):
        image_source = self.root / "garden scan.png"
        pdf_source = self.root / "garden scan.pdf"
        image = QImage(800, 360, QImage.Format.Format_RGB32)
        image.fill(Qt.GlobalColor.white)
        with QPainter(image) as painter:
            painter.setFont(QFont("Arial", 28))
            painter.drawText(50, 100, "Garden Inventory")
            painter.setFont(QFont("Arial", 16))
            painter.drawText(50, 170, "The garden has five raised beds.")
        self.assertTrue(image.save(str(image_source)))
        writer = QPdfWriter(str(pdf_source))
        writer.setResolution(96)
        width = writer.width()
        with QPainter(writer) as painter:
            painter.drawImage(QRectF(0, 0, width, width * image.height() / image.width()), image)
        del writer
        self.open_ocr()
        for source in (image_source, pdf_source):
            with self.subTest(source=source.suffix):
                self.choose_and_run(source)
                expected = source.name + " · OCR complete."
                feedback = "document.querySelector('.ocr-panel [role=status]')"
                self.wait_for(f"{feedback}.textContent.includes({json.dumps(expected)}) || "
                              f"({feedback}.dataset.kind === 'error' && "
                              f"{feedback}.textContent.startsWith({json.dumps(source.name)}))", timeout=20)
                self.assertIn(expected, self.js(f"{feedback}.textContent"))
                for label in ("Markdown", "JSON", "HTML"):
                    self.output(label)
                    selector = ".ocr-html" if label == "HTML" else ".ocr-source"
                    self.wait_for(f"document.querySelector('{selector}')?.textContent.includes('Garden Inventory')")
                job = self.request("/api/ocr")["job"]
                self.assertEqual((job["state"], job["pages"]), ("completed", 1))
                self.assertEqual(job["model"], "ibm-granite/granite-docling-v2-500m")
