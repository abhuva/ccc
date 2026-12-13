"""Route authenticated Monitor requests to the configured report owner."""

from base64 import b64encode
import json
import subprocess

from .contracts import VoiceError


OFFICE = r"""
$ErrorActionPreference='Stop'
Set-Location -LiteralPath (Join-Path $env:USERPROFILE 'Documents\GitHub\voice-harness')
[Console]::In.ReadLine() | & .\var\voice\runtime\python.exe -I -c "import runpy,sys;sys.path.insert(0,'src');runpy.run_module('voice_harness.kin_tell',run_name='__main__')"
exit $LASTEXITCODE
"""


def request(directory, data):
    route = directory / "kin-tell-office.json"
    try:
        try:
            target = json.loads(route.read_text("utf-8-sig"))
        except FileNotFoundError:
            from .kin_tell import execute
            return {"host": "This computer", **execute(directory, data)}
        if target != {"host": "office-pc"}:
            raise ValueError
        command = ["ssh", "-T", "-oBatchMode=yes", "-oStrictHostKeyChecking=yes", "-oConnectTimeout=6",
                   "office-pc", "powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand",
                   b64encode(OFFICE.encode("utf-16-le")).decode()]
        payload = json.dumps(data).encode("ascii")
        if len(payload) > 65536:
            raise ValueError
        result = subprocess.run(command, input=payload + b"\n", timeout=55, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, check=True,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        reply = json.loads(result.stdout)
        if not isinstance(reply, dict):
            raise ValueError
        return {"host": "Office PC", **reply}
    except (OSError, ValueError, subprocess.SubprocessError, RecursionError):
        raise VoiceError("Could not reach the report owner. Refresh to check the outcome before repeating.") from None
