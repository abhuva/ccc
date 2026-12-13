"""Qt transport, clock and durable file operations for Hermes."""

import json

from PyQt6.QtCore import QIODevice, QLockFile, QSaveFile, QTimer

from .contracts import VoiceError
from .hermes_api import HermesApi
from .hermes_workflow import HermesWorkflow


def file_lock(path):
    lock = QLockFile(str(path))
    lock.setStaleLockTime(0)
    return lock


class HermesRun(HermesWorkflow):
    def __init__(self, settings):
        api = HermesApi()

        def timer(check):
            poll = QTimer(api, interval=1500, singleShot=True)
            poll.timeout.connect(check)
            return poll

        super().__init__(settings, api=api, lock=file_lock, timer=timer, write=self._write)

    @staticmethod
    def _write(path, payload):
        try:
            file = QSaveFile(str(path))
            data = json.dumps(payload, ensure_ascii=False).encode()
            if file.open(QIODevice.OpenModeFlag.WriteOnly) and file.write(data) == len(data) and file.commit():
                return
        except (OSError, UnicodeError):
            pass
        raise VoiceError("Could not save Hermes chat.")
