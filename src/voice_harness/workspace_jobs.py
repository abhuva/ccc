"""Single same-user owner for work that continues after Monitor exits."""

from pathlib import Path
import sys
from time import monotonic

from PyQt6.QtCore import QCoreApplication, QLockFile, QTimer

from .code_graph import CodeGraph
from .code_graph_worker import ACTIVE, CodeGraphWorker
from .contracts import VoiceError
from .monitor_ipc import MonitorServer, socket_name
from .service_client import ServiceClient, launch_service
from .supernote_import import SupernoteImport
from .workspace_ocr import WorkspaceOCR


def destination(ocr):
    return [ocr.office.host, str(ocr.office.root)] if ocr.office else None


class JobService:
    def __init__(self, root, quit_service):
        self.quit = quit_service
        self.last_request = monotonic()
        self.graph = CodeGraphWorker(root)
        self.ocr = WorkspaceOCR(root / "var" / "ocr")
        self.notes = SupernoteImport(root / "var" / "supernote" / "inbox.sqlite3")

    def busy(self):
        return (self.graph.state["status"] in ACTIVE or self.ocr.worker is not None
                or self.notes._worker is not None)

    def dispatch(self, command, argument):
        self.last_request = monotonic()
        match command:
            case "graph":
                return self.graph.current()
            case "index":
                return self.graph.start(argument)
            case "cancel-index":
                return self.graph.cancel()
            case "ocr":
                return self.ocr.current()
            case "convert":
                if self.ocr.worker is not None:
                    raise VoiceError("Wait for the current OCR job to finish.")
                # Pin the freshly validated route for the lifetime of this conversion.
                self.ocr = WorkspaceOCR(self.ocr.directory)
                if argument["destination"] != destination(self.ocr):
                    raise VoiceError("The OCR destination changed. Reopen Monitor and select the file again.")
                self.ocr.select(argument["path"])
                return self.ocr.start(self.ocr.selection[0])
            case "cancel-ocr":
                return self.ocr.cancel(argument)
            case "supernote":
                return self.notes.current()
            case "import":
                return self.notes.change(argument)
            case "shutdown" if not self.busy():
                QTimer.singleShot(0, self.quit)
                return {}
        raise VoiceError("Unknown or unavailable workspace job command.")

    def refresh(self):
        if self.busy():
            self.last_request = monotonic()
        elif monotonic() - self.last_request >= 60:
            self.quit()

    def close(self):
        self.graph.close()
        self.ocr.close()
        self.notes.close()


class GraphClient:
    def __init__(self, root, service):
        self.index = CodeGraph(root)
        self.service = service

    def current(self):
        return self.service.request("graph")

    def start(self, revision):
        return self.service.request("index", revision)

    def cancel(self):
        return self.service.request("cancel-index")

    def close(self):
        pass


class OCRClient(WorkspaceOCR):
    """Keep the picker's opaque selection and large previews in the client."""

    def __init__(self, directory, service):
        super().__init__(directory)
        self.service = service

    def _selected(self, status):
        with self.lock:
            snapshot = self._snapshot(None)
            status["selection"] = snapshot["selection"]
            if not status["canCancel"]:
                status.update(office=snapshot["office"], configurationError=snapshot["configurationError"])
        return status

    def current(self):
        return self._selected(self.service.request("ocr"))

    def start(self, selection):
        with self.lock:
            if not self.selection or self.selection[0] != selection:
                raise VoiceError("Choose a file for OCR first.")
            path = str(self.selection[1])
        return self._selected(self.service.request("convert", {"path": path, "destination": destination(self)}))

    def cancel(self, ident):
        return self._selected(self.service.request("cancel-ocr", ident))


class NoteClient(SupernoteImport):
    def __init__(self, database, service):
        super().__init__(database)
        self.service = service

    def current(self):
        return self.service.request("supernote")

    def change(self, value):
        return self.service.request("import", value)


def clients(root):
    service = ServiceClient(root, "workspace-jobs", lambda path: launch_service(path, "voice_harness.workspace_jobs"))
    return (GraphClient(root, service), OCRClient(root / "var" / "ocr", service),
            NoteClient(root / "var" / "supernote" / "inbox.sqlite3", service))


def run(root):
    app = QCoreApplication(["workspace-jobs"])
    state = root / "var"
    state.mkdir(parents=True, exist_ok=True)
    owner = QLockFile(str(state / "workspace-jobs.lock"))
    owner.setStaleLockTime(0)
    if not owner.tryLock(0):
        return 0
    try:
        service = JobService(root, app.quit)
        server = MonitorServer(root, service, name=socket_name(root, "workspace-jobs"))
        try:
            return app.exec()
        finally:
            server.close()
    finally:
        owner.unlock()


if __name__ == "__main__":
    sys.exit(run(Path(sys.argv[sys.argv.index("--root") + 1]).resolve()))
