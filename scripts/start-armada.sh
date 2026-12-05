#!/usr/bin/env bash
set -euo pipefail
umask 077

data=${XDG_DATA_HOME:-$HOME/.local/share}/voice-harness
export PATH="$data/bin:$PATH"
view=()
if [[ ${1:-} == --host ]]; then
    shift
    executable=voice-harness
    view=(--headless)
elif [[ ${1:-} == --desktop ]]; then
    shift
    executable=voice-harness-monitor
else
    executable=voice-harness-monitor
    view=(--handheld)
fi
if [[ -f "$data/lib/libportaudio.so.2" ]]; then
    export VOICE_HARNESS_PORTAUDIO="$data/lib/libportaudio.so.2"
fi
if [[ -f "$data/lib/libonnxruntime.so" ]]; then
    export LD_LIBRARY_PATH="$data/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi
if [[ "$executable" == voice-harness && -d "$data/phone-runtime" ]]; then
    export PYTHONPATH="$data/phone-runtime${PYTHONPATH:+:$PYTHONPATH}"
fi
if [[ -n ${WAYLAND_DISPLAY:-} ]]; then
    export QT_QPA_PLATFORM=${QT_QPA_PLATFORM:-wayland}
fi
exec "$data/runtime/bin/$executable" --root "$data/state" --assets "$data/assets" "${view[@]}" "$@"
