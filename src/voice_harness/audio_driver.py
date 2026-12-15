"""Load PortAudio from the desktop or the Armada user's private library."""

import ctypes.util
import os
from threading import Lock

from .contracts import VoiceError


_import_lock = Lock()


def load_audio_driver():
    with _import_lock:
        library = os.environ.get("VOICE_HARNESS_PORTAUDIO")
        lookup = ctypes.util.find_library
        try:
            if library:
                # sounddevice uses ctypes discovery, which misses a user-local library
                # on bootc systems without a linker or a system ldconfig entry.
                ctypes.util.find_library = lambda name: library if name == "portaudio" else lookup(name)
            import sounddevice
            return sounddevice
        except (ImportError, OSError):
            raise VoiceError("PortAudio is unavailable. Check the native audio runtime.") from None
        finally:
            ctypes.util.find_library = lookup
