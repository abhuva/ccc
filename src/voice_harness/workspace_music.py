"""Connect Monitor to the independent music service and relay native selections."""

from secrets import token_urlsafe
from time import monotonic

from .contracts import VoiceError
from .service_client import ServiceClient, launch_service


def launch_music(root):
    return launch_service(root, "voice_harness.music_service")


class WorkspaceMusic(ServiceClient):
    def __init__(self, root, *, launch=launch_music):
        super().__init__(root, "music", launch)
        self.selection = None

    def read(self):
        return self.request("snapshot")

    def select(self, paths):
        token = token_urlsafe(24)
        with self.lock:
            self.selection = (token, paths, monotonic() + 60)
        return token

    def change(self, data):
        if isinstance(data, dict) and data.keys() == {"action", "selection"} and data["action"] == "add":
            with self.lock:
                selection = self.selection
                if selection is None or data["selection"] != selection[0] or monotonic() > selection[2]:
                    raise VoiceError("Choose the MP3 files again to add them.")
                self.selection = None
            return self.request("add", selection[1])
        return self.request("change", data)
