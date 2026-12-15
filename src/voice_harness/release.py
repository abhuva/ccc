"""Versions of this running process and its supported wire formats."""

import json
from pathlib import Path
import re


MANIFEST = json.loads(Path(__file__).with_name("release.json").read_text(encoding="utf-8"))
VERSION = MANIFEST["ccc"]
WORKER_PROTOCOL = MANIFEST["protocols"]["worker"]
MONITOR_PROTOCOL = MANIFEST["protocols"]["monitor"]


def version_parts(version):
    if not isinstance(version, str) or not re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,6}){2}", version):
        raise ValueError("Invalid CCC release.")
    return tuple(map(int, version.split(".")))


def compare_release(version):
    if version is None:
        return "unreported"
    local, remote = version_parts(VERSION), version_parts(version)
    if local == remote:
        return "current"
    return "older" if remote < local else "newer"
