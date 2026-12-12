"""Separate Kindroid's in-band program envelope from speakable text."""

import json

from .contracts import ToolIntent


OPEN, CLOSE = "<kr_action>", "</kr_action>"


def unique_object(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError
    return result


class ActionFilter:
    """Hold only a possible tag prefix between chunks. Never speak its payload."""

    def __init__(self):
        self.inside = False
        self.quoted = False
        self.escaped = False
        self.pending = ""
        self.raw = []

    def consume_payload(self, text):
        # A literal closing tag inside a JSON string must not release the
        # remaining arguments to speech, even for an invalid envelope.
        for char in text:
            if self.escaped:
                self.escaped = False
            elif self.quoted and char == "\\":
                self.escaped = True
            elif char == '"':
                self.quoted = not self.quoted

    def feed(self, chunk):
        self.raw.append(chunk)
        text = self.pending + chunk
        self.pending = ""
        visible = []
        start = 0
        while True:
            marker = CLOSE if self.inside else OPEN
            pos = text.find(marker, start)
            if pos < 0:
                for size in range(min(len(marker) - 1, len(text) - start), 0, -1):
                    if text.endswith(marker[:size]):
                        self.pending = marker[:size]
                        break
                part = text[start:len(text) - len(self.pending)]
                if self.inside:
                    self.consume_payload(part)
                else:
                    visible.append(part)
                return "".join(visible)
            if self.inside:
                self.consume_payload(text[start:pos])
                if self.quoted:
                    self.consume_payload(marker)
                    start = pos + len(marker)
                    continue
            else:
                visible.append(text[start:pos])
            self.inside = not self.inside
            start = pos + len(marker)

    def finish(self, *, allow_actions=True):
        raw = "".join(self.raw)
        prefix, tag, tail = raw.partition(OPEN)
        if not tag:
            return self.pending, None
        payload, end, suffix = tail.partition(CLOSE)
        invalid = ToolIntent("", {})
        if not end or len(payload) > 16_000 or raw.count(OPEN) != 1 or raw.count(CLOSE) != 1:
            return self.pending if not self.inside else "", invalid
        try:
            data = json.loads(payload, object_pairs_hook=unique_object)
            if (isinstance(data, dict) and set(data) == {"type", "program", "input"}
                    and data["type"] == "program" and isinstance(data["program"], str)
                    and isinstance(data["input"], dict)):
                details = call_details(data)
                # Inline and quoted examples remain inspectable without an executable name.
                if (not allow_actions or (prefix.strip() and suffix.strip())
                        or (prefix.strip() and not prefix.endswith("\n"))
                        or (suffix.strip() and not suffix.startswith(("\n", "\r\n")))
                        or "```" in prefix or "~~~" in prefix
                        or prefix.rstrip().endswith((":", "“", '"', "'"))):
                    return self.pending, ToolIntent("", {}, details)
                return self.pending, ToolIntent(data["program"], data["input"], details)
        except (ValueError, RecursionError):
            pass
        return self.pending, invalid


def call_details(data):
    """Display data only. Keep the provider envelope out of speech and model history."""
    # The supported programs have flat inputs. Avoid indent expansion on
    # arbitrarily nested provider data.
    flat = all(not isinstance(v, (list, dict)) for v in data["input"].values())
    return json.dumps(data, ensure_ascii=False, indent=2 if flat else None).encode(
        "utf-8", "backslashreplace").decode()


def display_parts(text):
    if OPEN not in text:
        return text, ""
    parser = ActionFilter()
    body = parser.feed(text)
    tail, intent = parser.finish(allow_actions=False)
    return (body + tail).strip(), intent.details
