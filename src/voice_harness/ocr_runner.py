"""Run a bounded offline conversion on a local or Office OCR node."""

from contextlib import nullcontext
import json
import os
from pathlib import Path
import subprocess
from time import monotonic

from .admission import available_memory
from .contracts import VoiceError
from .hardware import available_nvidia_vram
from .local_llama import MIB, VOICE_GPU_RESERVE_MIB, child_process, gpu_slot, process_group
from .ocr_convert import MODEL, REVISION, OCRInterrupted


STAGES = {
    "loading": "Loading Granite Docling V2…",
    "recognizing": "Recognizing the document…",
    "exporting": "Writing Markdown, JSON, and HTML…",
}


def run_conversion(source, output, stop, progress):
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        raise VoiceError("OCR needs the local Windows Docling V2 installation.")
    home = Path(local) / "DoclingV2"
    python = home / "venv" / "Scripts" / "python.exe"
    cache = home / "hub"
    weights = cache / f"models--{MODEL.replace('/', '--')}" / "snapshots" / REVISION / "model.safetensors"
    if not python.is_file() or not weights.is_file():
        raise VoiceError("Install Granite Docling V2 500M in the local DoclingV2 folder first.")

    try:
        device = (home / "device.txt").read_text(encoding="utf-8-sig").strip().lower()
    except FileNotFoundError:
        device = "cuda"
    except (OSError, UnicodeError):
        raise VoiceError("Could not read the local DoclingV2 device.txt setting.") from None
    if device not in {"cpu", "cuda"}:
        raise VoiceError("Set the local DoclingV2 device.txt to cpu or cuda.")

    # Keep a provisional allowance for conversion.
    memory = available_memory()
    if memory is None:
        raise VoiceError("OCR could not read available system RAM.")
    if memory < 3 * 1024 * MIB:
        raise VoiceError(f"OCR needs 3 GiB of available system RAM. {memory // MIB:,} MiB available.")
    environment = {key: os.environ[key] for key in (
        "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "PATH", "TEMP", "TMP", "USERPROFILE", "APPDATA",
        "LOCALAPPDATA", "PROGRAMDATA",
    ) if key in os.environ}
    environment.update(HF_HUB_CACHE=str(cache), HF_HUB_OFFLINE="1", HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
                       USE_HUB_KERNELS="NO")
    if device == "cpu":
        environment.update(OMP_NUM_THREADS="2", MKL_NUM_THREADS="2")
    command = [str(python), "-I", "-B", str(Path(__file__).with_name("ocr_convert.py")),
               str(source), str(output), device]
    with gpu_slot() if device == "cuda" else nullcontext():
        if device == "cuda":
            vram = available_nvidia_vram()
            if vram is None or vram < (3072 + VOICE_GPU_RESERVE_MIB) * MIB:
                raise VoiceError("OCR needs an NVIDIA memory reading with room for the model and the voice reserve.")
        if stop.is_set():
            raise OCRInterrupted
        deadline = monotonic() + 15 * 60
        with process_group() as (launch, _), child_process(
            command, launch, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env=environment, cwd=output,
        ) as child:
            previous = None
            pages = None
            while True:
                if stop.is_set():
                    raise OCRInterrupted
                if monotonic() >= deadline:
                    raise VoiceError("OCR stopped after 15 minutes. Try a shorter document.")
                # Read progress after polling so a finished child has published its final count.
                code = child.poll()
                try:
                    status = json.loads((output / "progress.json").read_bytes())
                except (FileNotFoundError, PermissionError):
                    status = None
                if status is not None and status != previous:
                    if status["pages"] is not None:
                        pages = status["pages"]
                    stage = status["stage"]
                    message = STAGES[stage]
                    if stage == "loading" and device == "cpu":
                        message = "Loading Granite Docling V2 on CPU…"
                    progress(message, pages)
                    previous = status
                if code is not None:
                    break
                stop.wait(.15)
    if code not in (0, 2):
        raise VoiceError("Docling could not convert this file. Check that the file opens and the local model is installed.")
    return code == 2, pages
