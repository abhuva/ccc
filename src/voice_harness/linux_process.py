"""Own the process group of a local service while it starts on Linux."""

import os
import signal
import subprocess


class LinuxProcess(subprocess.Popen):
    def close(self):
        # A connected service has an independent lifetime.
        self.poll()


class LinuxJob:
    def __init__(self):
        self.process = None

    def launch(self, args, **options):
        self.process = LinuxProcess(args, start_new_session=True, **options)
        return self.process

    def active(self):
        return self.process is not None and self.process.poll() is None

    def terminate(self):
        if not self.active():
            return
        try:
            os.killpg(self.process.pid, signal.SIGTERM)
            self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(self.process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            self.process.wait(timeout=3)
        except ProcessLookupError:
            self.process.poll()

    def close(self):
        self.process = None
