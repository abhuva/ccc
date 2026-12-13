"""Start an isolated same-user service and retry connection only before submission."""

import os
from pathlib import Path
import subprocess
import sys
from threading import Lock
from time import monotonic, sleep

from .contracts import VoiceError
from .monitor_ipc import LocalServiceUnavailable, local_exchange, socket_name


def launch_service(root, module):
    python = Path(sys.executable)
    if os.name == "nt" and python.with_name("pythonw.exe").is_file():
        python = python.with_name("pythonw.exe")
    command = [str(python), "-c", "import runpy, sys; sys.path.insert(0, sys.argv.pop(1)); "
               "runpy.run_module(sys.argv.pop(1), run_name='__main__')",
               str(Path(__file__).resolve().parents[1]), module, "--root", str(root)]
    # Both owners are local. Keep OS, desktop, SSH agent and device settings
    # without forwarding the host's provider credentials or Python overrides.
    allowed = {"PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "TMPDIR",
               "USERPROFILE", "USERNAME", "HOME", "HOMEDRIVE", "HOMEPATH", "LOCALAPPDATA", "APPDATA",
               "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "COMMONPROGRAMFILES", "SYSTEMDRIVE",
               "LANG", "LC_ALL", "DISPLAY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS",
               "SSH_AUTH_SOCK", "CUDA_PATH", "CUDA_VISIBLE_DEVICES", "QT_QPA_PLATFORM"}
    environment = {key: value for key, value in os.environ.items() if key.upper() in allowed}
    options = ({"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP}
               if os.name == "nt" else {"start_new_session": True})
    return subprocess.Popen(command, env=environment, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **options)


class ServiceClient:
    def __init__(self, root, service, launch):
        self.root = root
        self.name = socket_name(root, service)
        self.launch = launch
        self.lock = Lock()
        self.next_launch = 0
        self.process = None

    def request(self, command, argument=None):
        deadline = monotonic() + 1.5
        while True:
            try:
                return local_exchange(self.name, command, argument, connect_timeout=75)
            except LocalServiceUnavailable:
                if monotonic() >= deadline:
                    code = self.process.poll() if self.process is not None else None
                    if code is not None:
                        raise VoiceError(f"The local service exited during startup (exit code {code}). "
                                         "Check the Monitor runtime and installation.") from None
                    raise VoiceError("The local service is starting. Try again shortly.") from None
                with self.lock:
                    if monotonic() >= self.next_launch and (not self.process or self.process.poll() is not None):
                        self.next_launch = monotonic() + 3
                        try:
                            self.process = self.launch(self.root)
                        except OSError:
                            raise VoiceError("Could not start the local service.") from None
                sleep(.05)
            except ConnectionError:
                raise VoiceError("The local service disconnected. Check the saved state before retrying.") from None
