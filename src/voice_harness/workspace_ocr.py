"""Own a local OCR claim, its status, and its three document exports."""

from contextlib import ExitStack
import json
import logging
from pathlib import Path
import re
from threading import Event, Lock, Thread
from uuid import uuid4

from .contracts import VoiceError
from .local_llama import MIB, gpu_slot
from .ocr_runner import run_conversion
from .ocr_convert import FILE_TYPES, FORMATS, MODEL, REVISION, OCRInterrupted
from .office_ocr import OfficeOCR
from .private_storage import protect_directory


ACTIVE = {"running", "cancelling"}
RESULTS = {"completed", "partial"}
PREVIEW_LIMIT = 8 * MIB


class WorkspaceOCR:
    def __init__(self, directory, convert=run_conversion):
        self.directory = directory
        self.record = directory / "job.json"
        self.office_error = None
        try:
            self.office = OfficeOCR.load(directory.with_name("ocr-office.json"))
        except VoiceError as exc:
            self.office = None
            self.office_error = str(exc)
        self.convert = self.office.convert if self.office else convert
        self.lock = Lock()
        self.stop = Event()
        self.selection = None
        self.worker = None
        self.closed = False
        self.prepared = False

    @property
    def picker_root(self):
        return str(self.office.root) if self.office else ""

    def _read(self):
        try:
            job = json.loads(self.record.read_bytes())
            if not isinstance(job, dict) or not re.fullmatch(r"[a-f0-9]{32}", job.get("id", "")):
                raise ValueError
            return job
        except FileNotFoundError:
            return None
        except (ValueError, TypeError):
            raise VoiceError("Could not read the previous OCR job.") from None

    def _save(self, job):
        temporary = self.record.with_suffix(".tmp")
        try:
            temporary.write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")
            temporary.replace(self.record)
        finally:
            temporary.unlink(missing_ok=True)

    def _snapshot(self, job):
        selected = self.selection
        return {"selection": {"id": selected[0], "name": selected[1].name} if selected else None, "job": job,
                "office": self.office is not None, "configurationError": self.office_error,
                "canCancel": bool(self.worker and job and job["state"] == "running")}

    def current(self):
        with self.lock:
            job = self._read()
            if job and job["state"] in ACTIVE and self.worker is None:
                try:
                    with gpu_slot(self.directory / "run.lock"):
                        job = self._read()
                        if job["state"] in ACTIVE:
                            job.update(state="interrupted", message="The OCR job owner stopped before conversion finished.")
                            self._save(job)
                except VoiceError:
                    pass
            return self._snapshot(job)

    def select(self, path):
        if self.office_error:
            raise VoiceError(self.office_error)
        source = Path(path)
        if source.suffix.lower() not in FILE_TYPES or not source.is_file():
            raise VoiceError("Choose a PDF or a supported image file.")
        if self.office:
            self.office.relative(source)
        with self.lock:
            self.selection = uuid4().hex, source.resolve()

    def change(self, request):
        if not isinstance(request, dict):
            raise ValueError
        if request.get("action") == "start":
            return self.start(request.get("selection"))
        if request.get("action") == "cancel":
            return self.cancel(request.get("job"))
        raise ValueError

    def start(self, selection):
        with self.lock:
            if self.closed or self.worker is not None:
                raise VoiceError("Wait for the current OCR job to finish.")
            if self.selection is None or self.selection[0] != selection:
                raise VoiceError("Choose a file for OCR first.")
            if not self.prepared:
                protect_directory(self.directory)
                self.prepared = True
            lease = ExitStack()
            try:
                lease.enter_context(gpu_slot(self.directory / "run.lock"))
            except VoiceError:
                raise VoiceError("Another Monitor is running OCR for this workspace.") from None
            try:
                previous = self._read()
                source = self.selection[1]
                job = {"id": uuid4().hex, "name": source.name, "state": "running",
                       "message": "Preparing Office PC OCR…" if self.office else "Checking the local OCR runtime…",
                       "pages": None, "destination": "Office PC" if self.office else "This PC",
                       "model": MODEL, "revision": REVISION}
                self._save(job)
                self.stop.clear()
                self.worker = Thread(target=self._run, args=(job, source, previous, lease),
                                     name="workspace-ocr", daemon=True)
                self.worker.start()
            except BaseException:
                self.worker = None
                lease.close()
                raise
            return self._snapshot(dict(job))

    def cancel(self, ident):
        with self.lock:
            job = self._read()
            if self.worker and job and job["id"] == ident and job["state"] == "running":
                self.stop.set()
                job.update(state="cancelling", message="Cancelling OCR…")
                self._save(job)
            return self._snapshot(job)

    def _erase_outputs(self, ident):
        folder = self.directory / ident
        try:
            for name in (*(f"result.{extension}" for extension in FORMATS), "progress.json", "progress.tmp"):
                (folder / name).unlink(missing_ok=True)
            folder.rmdir()
        except OSError:
            pass

    def _run(self, job, source, previous, lease):
        output = self.directory / job["id"]

        def progress(message, pages):
            with self.lock:
                if not self.stop.is_set():
                    job.update(message=message, pages=pages)
                    self._save(job)

        state, message = "failed", "The local OCR process stopped unexpectedly."
        try:
            if previous:
                self._erase_outputs(previous["id"])
            output.mkdir()
            partial, pages = self.convert(source, output, self.stop, progress)
            if not all((output / f"result.{extension}").is_file() for extension in FORMATS):
                raise VoiceError("Docling did not write all three exports.")
            job["pages"] = pages
            if partial:
                state, message = "partial", "OCR returned partial results. Review the exports for missing content."
            else:
                state, message = "completed", "OCR complete."
        except OCRInterrupted:
            pass
        except VoiceError as exc:
            message = str(exc)
        except OSError:
            message = "Could not read the selected file or save the local OCR exports."
        except Exception:
            logging.getLogger(__name__).error("Unexpected local OCR process failure.")
        finally:
            with self.lock:
                if self.stop.is_set():
                    state = "interrupted" if self.closed else "cancelled"
                    message = "The OCR job owner stopped before conversion finished." if self.closed else "OCR cancelled."
                try:
                    if state not in RESULTS:
                        self._erase_outputs(job["id"])
                    job.update(state=state, message=message)
                    self._save(job)
                finally:
                    lease.close()
                    self.worker = None

    def result(self, ident, extension):
        if extension not in FORMATS:
            raise ValueError
        with self.lock:
            job = self._read()
            if not job or job["id"] != ident or job["state"] not in RESULTS:
                raise VoiceError("The selected OCR result is no longer available.")
            folder = self.directory / job["id"]
            with (folder / f"result.{extension}").open("rb") as file:
                body = file.read(PREVIEW_LIMIT + 1)
            return {"text": body[:PREVIEW_LIMIT].decode("utf-8", errors="replace"),
                    "truncated": len(body) > PREVIEW_LIMIT, "folder": str(folder)}

    def close(self):
        with self.lock:
            self.closed = True
            self.stop.set()
            worker = self.worker
        if worker:
            worker.join(timeout=6)
