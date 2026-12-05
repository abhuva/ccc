"""Invoke the installed Pocket TTS encoder with a private reference."""

import subprocess
import os
import sys
from tempfile import TemporaryFile
import time

from .contracts import VoiceError


class PocketEncoder:
    def __init__(self, directory, *, process_started=None):
        self.directory = directory
        self.process_started = process_started

    def check(self):
        files = (self.executable, "cloning.yaml", "cloning.safetensors", "tokenizer.model")
        if not all((self.directory / name).is_file() for name in files):
            raise VoiceError("Restore the Pocket TTS encoder and 18M cloning files in the speech bundle.")

    @property
    def executable(self):
        return "pocket-tts" if sys.platform == "linux" else "voice-clone.exe"

    def export(self, reference, profile, stop):
        if stop.is_set():
            return False
        options = ["--config", "cloning.yaml"] if sys.platform == "linux" else []
        flags = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
        try:
            with TemporaryFile() as errors, subprocess.Popen(
                [str(self.directory / self.executable), "export-voice", *options, str(reference), str(profile)],
                cwd=self.directory, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=errors, **flags,
            ) as child:
                try:
                    if self.process_started is not None:
                        self.process_started(child.pid)
                    deadline = time.monotonic() + 180
                    while not stop.is_set():
                        try:
                            code = child.wait(timeout=0.15)
                        except subprocess.TimeoutExpired:
                            if time.monotonic() >= deadline:
                                raise VoiceError("Voice cloning exceeded its three-minute limit.")
                            continue
                        if code == 0:
                            return True
                        errors.seek(0)
                        if code in (0xC0000017, 0xC000012D) or b"memory allocation" in errors.read(16384):
                            raise VoiceError("The host ran out of memory while cloning. Reduce the reference duration.")
                        raise VoiceError("Pocket TTS could not encode the reference. Check the cloning files and disk space.")
                    return False
                finally:
                    if child.poll() is None:
                        child.kill()
                        child.wait()
        except OSError:
            raise VoiceError("Could not run the Pocket TTS encoder from the speech bundle.") from None
