#!/usr/bin/env bash
# Install Monitor and its headless host for the current Armada user.
set -euo pipefail
umask 077

if [[ $(uname -s) != Linux || $(uname -m) != aarch64 || $EUID -eq 0 ]]; then
    echo 'Run this installer as the desktop user on ARM64 Linux.' >&2
    exit 1
fi

repo=$(cd -- "$(dirname -- "$0")/.." && pwd)
share=${XDG_DATA_HOME:-$HOME/.local/share}
data=$share/voice-harness
if (( $# > 1 )) || [[ $# -eq 1 && $1 != --phone ]]; then
    echo 'Usage: setup-armada.sh [--phone]' >&2
    exit 2
fi
mkdir -p -- "$data/bin" "$data/state" "$data/assets" "$share/applications"

if [[ -x "$data/bin/uv" ]]; then
    uv=$data/bin/uv
else
    uv=$(command -v uv) || { echo 'Install uv or place it in the Voice Harness bin directory.' >&2; exit 1; }
fi
UV_PROJECT_ENVIRONMENT="$data/runtime" "$uv" sync --project "$repo" --locked --python 3.13 --extra monitor
if [[ ${1:-} == --phone ]]; then
    "$uv" pip install --target "$data/phone-runtime" --python "$data/runtime/bin/python" \
        --only-binary :all: -r "$repo/requirements-phone.txt"
fi
install -m 0700 -- "$repo/scripts/start-armada.sh" "$data/bin/start-monitor"

python3 - "$data/bin/start-monitor" "$share/applications/voice-harness.desktop" <<'PY'
from pathlib import Path
import sys

launcher = sys.argv[1]
if "\n" in launcher or "\r" in launcher:
    raise SystemExit("Use a launcher path without line breaks.")
launcher = launcher.replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`").replace("$", "\\$")
command = '"' + launcher.replace("%", "%%") + '"'
Path(sys.argv[2]).write_text(f"""[Desktop Entry]
Version=1.0
Type=Application
Name=Voice Harness
Exec={command}
Icon=applications-multimedia
Terminal=false
Categories=AudioVideo;Utility;
Actions=DesktopLayout;

[Desktop Action DesktopLayout]
Name=Open desktop layout
Exec={command} --desktop
""", encoding="utf-8")
PY

printf 'Voice Harness is available in the KDE application launcher.\n'
