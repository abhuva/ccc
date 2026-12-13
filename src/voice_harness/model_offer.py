"""Model identity shared by planning, enrollment and transport."""

from dataclasses import dataclass


CAPABILITIES = ("stt", "tts", "decision", "completion")


@dataclass(frozen=True)
class Offer:
    kind: str
    model: str
    backend: str
    preset: str = ""
    voice_version: str = ""

    def __post_init__(self):
        if (self.kind not in CAPABILITIES or self.backend not in ("cpu", "cuda", "vulkan")
                or not isinstance(self.model, str) or not 1 <= len(self.model) <= 80
                or not isinstance(self.preset, str) or len(self.preset) > 80
                or not isinstance(self.voice_version, str) or len(self.voice_version) > 128):
            raise ValueError("Invalid worker model identity.")
